import hashlib
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from durable_upload import DurableUploadSandbox
from synthetic_jobs import JobRejected, SyntheticJobs


class SyntheticJobTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.uploads = DurableUploadSandbox(root / "test.sqlite")
        self.jobs = SyntheticJobs(self.uploads)
        self.owner = "synthetic-owner"
        self.other = "synthetic-other"
        self.data = b"abc"
        self.sha = hashlib.sha256(self.data).hexdigest()

    def upload(self, owner=None, *, finish=True):
        owner = owner or self.owner
        grant = self.uploads.create(owner, len(self.data), self.sha)
        if finish:
            self.uploads.put_part(owner, grant.upload_id, grant.token, 1, self.data, self.sha)
            self.uploads.complete(owner, grant.upload_id, self.sha)
        return grant.upload_id

    def test_unfinished_or_foreign_upload_cannot_be_submitted(self):
        unfinished = self.upload(finish=False)
        foreign = self.upload(self.other)
        for key, source, error in (
            ("key1", unfinished, "upload_not_quarantined"),
            ("key2", foreign, "upload_not_found"),
        ):
            with self.subTest(key=key), self.assertRaisesRegex(JobRejected, f"^{error}$"):
                self.jobs.create(self.owner, source, key)

    def test_concurrent_retries_keep_one_id_and_one_claim(self):
        verified = self.upload()
        gate = Barrier(5)

        def create(_):
            gate.wait(timeout=5)
            return self.jobs.create(self.owner, verified, "same-key")

        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs = list(pool.map(create, range(5)))
        self.assertEqual(len({j["id"] for j in jobs}), 1)
        with self.assertRaisesRegex(JobRejected, "^job_conflict$"):
            self.jobs.create(self.owner, self.upload(), "same-key")
        self.assertEqual(self.jobs.claim(), jobs[0]["id"])
        self.assertIsNone(self.jobs.claim())

    def test_running_cancellation_waits_for_synthetic_ack_and_blocks_publication(self):
        claimed = self.jobs.create(self.owner, self.upload(), "a")["id"]
        self.assertEqual(self.jobs.claim(), claimed)
        with self.assertRaisesRegex(JobRejected, "^job_not_found$"):
            self.jobs.cancel(self.other, claimed)
        self.assertEqual(self.jobs.cancel(self.owner, claimed)["state"], "cancel_requested")
        with self.assertRaisesRegex(JobRejected, "^report_unavailable$"):
            self.jobs.result(self.owner, claimed)
        self.jobs.finish(claimed)
        self.assertEqual(self.jobs.status(self.owner, claimed)["state"], "cancelled")
        with self.assertRaisesRegex(JobRejected, "^report_unavailable$"):
            self.jobs.result(self.owner, claimed)

    def test_source_revocation_stops_running_job_report(self):
        upload_id = self.upload()
        job_id = self.jobs.create(self.owner, upload_id, "race")["id"]
        self.assertEqual(self.jobs.claim(), job_id)
        self.uploads.cancel(self.owner, upload_id)
        self.assertEqual(self.jobs.status(self.owner, job_id)["state"], "cancel_requested")
        self.jobs.finish(job_id)
        self.assertEqual(self.jobs.status(self.owner, job_id)["state"], "cancelled")
        with self.assertRaisesRegex(JobRejected, "^report_unavailable$"):
            self.jobs.result(self.owner, job_id)

    def test_enqueue_after_source_cancel_is_blocked(self):
        upload_id = self.upload()
        self.uploads.cancel(self.owner, upload_id)
        with self.assertRaisesRegex(JobRejected, "^upload_not_quarantined$"):
            self.jobs.create(self.owner, upload_id, "cancel-first")
        self.assertIsNone(self.jobs.claim())


if __name__ == "__main__":
    unittest.main()
