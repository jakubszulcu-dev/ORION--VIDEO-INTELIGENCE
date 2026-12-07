import hashlib
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from threading import Barrier

from server_sandbox import MAX_SESSIONS, SESSION_SECONDS, UploadRejected, UploadSandbox


def digest(data):
    return hashlib.sha256(data).hexdigest()


class UploadSandboxTest(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.service = UploadSandbox(clock=lambda: self.now)
        self.owner = "test-owner"
        self.parts = (b"1111", b"2222", b"3333", b"4444", b"55")
        self.checksum = digest(b"".join(self.parts))
        self.grant = self.service.create(self.owner, 18, self.checksum)

    def put(self, number, value=None, checksum=None):
        data = self.parts[number - 1] if value is None else value
        self.service.put_part(
            self.owner, self.grant.upload_id, self.grant.token, number, data,
            digest(data) if checksum is None else checksum,
        )

    def status(self):
        return self.service.status(self.owner, self.grant.upload_id)

    def test_disconnect_resume_skips_confirmed_parts_and_keeps_final_short_chunk(self):
        for number in (1, 2, 3):
            self.put(number)
        self.assertEqual(self.status().confirmed, (1, 2, 3))
        self.assertEqual(self.status().received_bytes, 12)
        for missing in sorted(set(range(1, 6)) - set(self.status().confirmed)):
            self.put(missing)
        result = self.service.complete(self.owner, self.grant.upload_id, self.checksum)
        self.assertEqual((result.state, result.received_bytes), ("quarantined", 18))
        with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
            self.put(5)

    def test_retry_after_lost_ack_does_not_count_twice(self):
        self.put(1)
        self.put(1)
        self.assertEqual((self.status().confirmed, self.status().received_bytes), ((1,), 4))

    def test_conflicting_retry_cannot_replace_the_original(self):
        self.put(1)
        with self.assertRaisesRegex(UploadRejected, "^part_conflict$"):
            self.put(1, b"0000")
        for number in range(2, 6):
            self.put(number)
        self.assertEqual(
            self.service.complete(self.owner, self.grant.upload_id, self.checksum).state,
            "quarantined",
        )

    def test_concurrent_retries_are_atomic(self):
        gate = Barrier(8)

        def retry(_):
            gate.wait(timeout=5)
            self.put(1)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(retry, range(8)))
        self.assertEqual(self.status().received_bytes, 4)

    def test_missing_parts_and_out_of_order_chunks(self):
        self.put(3)
        self.assertEqual(self.status().confirmed, (3,))
        with self.assertRaisesRegex(UploadRejected, "^missing_parts$"):
            self.service.complete(self.owner, self.grant.upload_id, self.checksum)
        self.assertEqual(self.status().state, "receiving")

    def test_wrong_owner_gets_same_error_as_missing_id_even_with_token(self):
        for action in [
            lambda: self.service.status("other", self.grant.upload_id),
            lambda: self.service.status("other", "x" * 43),
            lambda: self.service.cancel("other", self.grant.upload_id),
            lambda: self.service.complete("other", self.grant.upload_id, self.checksum),
            lambda: self.service.put_part(
                "other", self.grant.upload_id, self.grant.token, 1, b"1111", digest(b"1111"),
            ),
        ]:
            with self.assertRaisesRegex(UploadRejected, "^upload_not_found$"):
                action()

    def test_token_is_revoked_and_no_late_part_can_resurrect_cancelled_upload(self):
        self.put(1)
        cancelled = self.service.cancel(self.owner, self.grant.upload_id)
        self.assertEqual((cancelled.state, cancelled.received_bytes), ("cancelled", 0))
        self.assertEqual(self.service.cancel(self.owner, self.grant.upload_id), cancelled)
        with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
            self.put(2)
        with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
            self.service.complete(self.owner, self.grant.upload_id, self.checksum)
        self.assertEqual(self.status().confirmed, ())

    def test_good_digest_per_part_cannot_hide_wrong_whole_checksum(self):
        self.put(1, b"0000")
        for number in range(2, 6):
            self.put(number)
        with self.assertRaisesRegex(UploadRejected, "^complete_digest_mismatch$"):
            self.service.complete(self.owner, self.grant.upload_id, self.checksum)
        self.assertEqual((self.status().state, self.status().received_bytes), ("rejected", 0))
        with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
            self.put(1)

    def test_bad_part_number_length_and_digest_never_advance(self):
        for part, value, checksum, code in [
            (0, b"1111", digest(b"1111"), "invalid_part"),
            (6, b"1111", digest(b"1111"), "invalid_part"),
            (True, b"1111", digest(b"1111"), "invalid_part"),
            (5, b"5555", digest(b"5555"), "invalid_part_length"),
            (1, b"111", digest(b"111"), "invalid_part_length"),
            (1, b"1111", "0" * 64, "invalid_part_digest"),
        ]:
            with self.subTest(code=code, part=part), self.assertRaisesRegex(
                UploadRejected, f"^{code}$",
            ):
                self.put(part, value, checksum)
        self.assertEqual(self.status().received_bytes, 0)

    def test_token_is_not_in_status_or_grant_repr_and_cannot_cross_sessions(self):
        other = self.service.create(self.owner, 4, digest(b"1111"))
        with self.assertRaisesRegex(UploadRejected, "^invalid_token$"):
            self.service.put_part(
                self.owner, other.upload_id, self.grant.token, 1, b"1111", digest(b"1111"),
            )
        self.assertNotIn("token", asdict(self.status()))
        self.assertNotIn(self.grant.token, repr(self.grant))

    def test_expiry_and_fixture_capacity(self):
        for _ in range(MAX_SESSIONS - 1):
            self.service.create(self.owner, 4, digest(b"1111"))
        with self.assertRaisesRegex(UploadRejected, "^fixture_capacity$"):
            self.service.create(self.owner, 4, digest(b"1111"))
        self.now += SESSION_SECONDS
        with self.assertRaisesRegex(UploadRejected, "^upload_not_found$"):
            self.put(1)
        self.service.create(self.owner, 4, digest(b"1111"))

    def test_create_requires_owner_length_and_lowercase_digest(self):
        for owner, length, checksum, code in [
            ("", 4, self.checksum, "missing_owner"),
            (self.owner, True, self.checksum, "invalid_upload_length"),
            (self.owner, 21, self.checksum, "invalid_upload_length"),
            (self.owner, 4, "F" * 64, "invalid_digest"),
        ]:
            with self.assertRaisesRegex(UploadRejected, f"^{code}$"):
                self.service.create(owner, length, checksum)

    def test_cancel_racing_with_last_chunk_never_exposes_partial_result(self):
        for number in range(1, 5):
            self.put(number)
        gate = Barrier(2)

        def finish_part():
            gate.wait(timeout=5)
            try:
                self.put(5)
            except UploadRejected as exc:
                self.assertEqual(str(exc), "upload_closed")

        with ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(finish_part)
            gate.wait(timeout=5)
            self.service.cancel(self.owner, self.grant.upload_id)
            worker.result(timeout=5)
        self.assertEqual((self.status().state, self.status().received_bytes), ("cancelled", 0))

    def test_wrong_finalize_digest_does_not_change_state(self):
        for number in range(1, 6):
            self.put(number)
        with self.assertRaisesRegex(UploadRejected, "^invalid_complete_digest$"):
            self.service.complete(self.owner, self.grant.upload_id, "0" * 64)
        self.assertEqual(self.status().state, "receiving")
        result = self.service.complete(self.owner, self.grant.upload_id, self.checksum)
        self.assertEqual(result.state, "quarantined")
        self.assertEqual(self.service.cancel(self.owner, self.grant.upload_id).received_bytes, 0)
