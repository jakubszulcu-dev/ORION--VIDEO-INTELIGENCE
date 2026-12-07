import json
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import test_server_sandbox as shared
from durable_upload import DurableUploadSandbox
from server_sandbox import UploadRejected


def crash_probe():
    """Only invoked by the synthetic child process harness."""
    path, phase, action, args = json.load(sys.stdin)

    class Probe(DurableUploadSandbox):
        def _connect(self):
            db = super()._connect()
            if phase == "before":
                def halt(statement):
                    if statement == "COMMIT":
                        os._exit(71)
                db.set_trace_callback(halt)
            return db

    probe = Probe(Path(path))
    if action == "put_part":
        probe.put_part(*args[:-2], bytes.fromhex(args[-2]), args[-1])
    elif action == "complete":
        probe.complete(*args)
    else:
        raise ValueError("unexpected test operation")
    os._exit(72)


class DurableUploadTest(shared.UploadSandboxTest):
    def setUp(self):
        super().setUp()
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "fixture.sqlite3"
        self.service = DurableUploadSandbox(self.path, clock=lambda: self.now)
        self.grant = self.service.create(self.owner, 18, self.checksum)

    def test_part_ack_lost_at_process_boundary_before_and_after_commit(self):
        # The child uses wall time, so use the same clock in the parent for this test.
        self.service = DurableUploadSandbox(self.path)
        self.grant = self.service.create(self.owner, 18, self.checksum)
        args = [self.owner, self.grant.upload_id, self.grant.token, 1, "31313131",
                shared.digest(self.parts[0])]
        self.crash("before", "put_part", args, 71)
        self.service = DurableUploadSandbox(self.path)
        self.assertEqual(self.status().confirmed, ())
        self.crash("after", "put_part", args, 72)
        self.service = DurableUploadSandbox(self.path)
        self.assertEqual((self.status().confirmed, self.status().received_bytes), ((1,), 4))
        for index in range(1, 6):
            self.put(index)
        self.assertEqual(self.status().received_bytes, 18)
        self.assertEqual(self.service.complete(self.owner, self.grant.upload_id,
                                               self.checksum).state, "quarantined")

    def test_completed_upload_replays_after_commit_without_a_response(self):
        self.service = DurableUploadSandbox(self.path)
        self.grant = self.service.create(self.owner, 18, self.checksum)
        for index in range(1, 6):
            self.put(index)
        args = [self.owner, self.grant.upload_id, self.checksum]
        self.crash("after", "complete", args, 72)
        self.service = DurableUploadSandbox(self.path)
        snapshot = self.status()
        self.assertEqual((snapshot.state, snapshot.received_bytes), ("quarantined", 18))
        self.assertEqual(self.service.complete(*args), snapshot)
        with self.assertRaisesRegex(UploadRejected, "^invalid_complete_digest$"):
            self.service.complete(self.owner, self.grant.upload_id, "0" * 64)
        self.service.cancel(self.owner, self.grant.upload_id)
        with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
            DurableUploadSandbox(self.path).complete(*args)

    def crash(self, phase, action, args, expected):
        process = subprocess.run(
            [sys.executable, "-c", "from test_durable_upload import crash_probe; crash_probe()"],
            input=json.dumps([str(self.path), phase, action, args]),
            capture_output=True, text=True, timeout=10, check=False,
        )
        self.assertEqual(process.returncode, expected, process.stderr)

    def test_cancel_before_waiting_write_or_finalize_prevents_publication(self):
        for action in ("part", "complete"):
            with self.subTest(action=action):
                self.grant = self.service.create(self.owner, 18, self.checksum)
                for index in range(1, 5 if action == "part" else 6):
                    self.put(index)
                waiting, proceed = Event(), Event()

                class Paused(DurableUploadSandbox):
                    def _apply(self, operation):
                        waiting.set()
                        if not proceed.wait(5):
                            raise TimeoutError("test did not release paused operation")
                        return super()._apply(operation)

                late = Paused(self.path, clock=lambda: self.now)
                key = (self.owner, self.grant.upload_id)

                def operation():
                    if action == "part":
                        data = self.parts[4]
                        return late.put_part(*key, self.grant.token, 5, data, shared.digest(data))
                    return late.complete(*key, self.checksum)

                with ThreadPoolExecutor(max_workers=1) as pool:
                    write = pool.submit(operation)
                    try:
                        self.assertTrue(waiting.wait(5))
                        self.assertEqual(self.service.cancel(*key).state, "cancelled")
                    finally:
                        proceed.set()
                    with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
                        write.result(timeout=5)

                restored = DurableUploadSandbox(self.path, clock=lambda: self.now).status(*key)
                self.assertEqual((restored.state, restored.confirmed, restored.received_bytes),
                                 ("cancelled", (), 0))

    def test_cancel_waits_for_inflight_write_then_clears_its_receipt(self):
        key = (self.owner, self.grant.upload_id)
        staged, begin_cancel, release = Event(), Event(), Event()

        class PausedWriter(DurableUploadSandbox):
            def _connect(self):
                db = super()._connect()

                def trace(statement):
                    if statement == "COMMIT":
                        staged.set()
                        release.wait(5)

                db.set_trace_callback(trace)
                return db

        class Canceller(DurableUploadSandbox):
            def _connect(self):
                db = super()._connect()

                def trace(statement):
                    if statement == "BEGIN IMMEDIATE":
                        begin_cancel.set()

                db.set_trace_callback(trace)
                return db

        writer = PausedWriter(self.path, clock=lambda: self.now)
        canceller = Canceller(self.path, clock=lambda: self.now)
        data = self.parts[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            put = pool.submit(writer.put_part, *key, self.grant.token, 1, data, shared.digest(data))
            try:
                self.assertTrue(staged.wait(5))
                cancel = pool.submit(canceller.cancel, *key)
                self.assertTrue(begin_cancel.wait(5))
                self.assertFalse(cancel.done())
            finally:
                release.set()
            put.result(timeout=5)
            self.assertEqual(cancel.result(timeout=5).state, "cancelled")
        restored = self.status()
        self.assertEqual((restored.state, restored.confirmed, restored.received_bytes),
                         ("cancelled", (), 0))

    def test_cancel_after_successful_quarantine_remains_terminal(self):
        key = (self.owner, self.grant.upload_id)
        for index in range(1, 6):
            self.put(index)
        other = DurableUploadSandbox(self.path, clock=lambda: self.now)
        self.assertEqual(other.complete(*key, self.checksum).state, "quarantined")
        self.assertEqual(self.service.cancel(*key).state, "cancelled")
        self.assertEqual(other.status(*key).received_bytes, 0)
        with self.assertRaisesRegex(UploadRejected, "^upload_closed$"):
            other.complete(*key, self.checksum)


if __name__ == "__main__":
    unittest.main()
