import hashlib
import http.client
import json
import socket
import subprocess
import unittest
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread

from durable_upload import DurableUploadSandbox
from http_fixture import fixture_http
from synthetic_jobs import SyntheticJobs


def digest(data):
    return hashlib.sha256(data).hexdigest()


class HttpUploadTest(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(TemporaryDirectory())
        self.path = Path(self.temp) / "upload.sqlite"
        self.owner = "Bearer synthetic-owner"
        self.other = "Bearer synthetic-other"
        self.identity = {self.owner: "test-owner", self.other: "test-other"}
        self.first, self.second = b"abcd", b"ef"
        self.sha = digest(self.first + self.second)

    @contextmanager
    def server(self, drop=lambda method, path: False, *, jobs=None):
        with fixture_http(DurableUploadSandbox(self.path), self.identity, drop, jobs=jobs) as server:
            runner = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
            runner.start()
            try:
                yield server.server_port
            finally:
                server.shutdown()
                runner.join(5)

    def call(self, port, verb, path, body=None, headers=None, auth=None):
        request_headers = {"Authorization": self.owner if auth is None else auth, **(headers or {})}
        if isinstance(body, dict):
            request_headers["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as conn:
            conn.request(verb, path, body, request_headers)
            with conn.getresponse() as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None, response.headers

    def start(self, port):
        status, grant, headers = self.call(
            port, "POST", "/v1/uploads", {"content_length": 6, "sha256": self.sha},
        )
        self.assertEqual(status, 201)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Pragma"], "no-cache")
        return "/v1/uploads/" + grant["upload_id"], grant["upload_token"]

    def put(self, port, path, token, index, data):
        return self.call(port, "PUT", f"{path}/parts/{index}", data, {
            "Upload-Token": token, "X-Chunk-SHA256": digest(data),
        })

    def test_synthetic_job_and_report_survive_http_restart_without_duplicate_jobs(self):
        jobs = SyntheticJobs(DurableUploadSandbox(self.path))
        with self.server(lambda method, path: path == "/v1/jobs", jobs=jobs) as port:
            path, token = self.start(port)
            self.assertEqual(self.put(port, path, token, 1, self.first)[0], 204)
            request, key = {"upload_id": path.rsplit("/", 1)[-1]}, {"Idempotency-Key": "test-key"}
            self.assertEqual(self.call(port, "POST", "/v1/jobs", request, key)[0], 409)
            self.assertEqual(self.put(port, path, token, 2, self.second)[0], 204)
            self.assertEqual(self.call(port, "POST", path + "/complete", {"sha256": self.sha})[0],
                             200)
            with self.assertRaises(http.client.RemoteDisconnected):
                self.call(port, "POST", "/v1/jobs", request, key)

        jobs = SyntheticJobs(DurableUploadSandbox(self.path))
        with self.server(jobs=jobs) as port:
            code, job, _ = self.call(port, "POST", "/v1/jobs", request, key)
            self.assertEqual((code, job["state"]), (200, "queued"))
            job_path = "/v1/jobs/" + job["id"]
            self.assertEqual(self.call(port, "GET", job_path, auth=self.other)[0], 404)
            self.assertEqual(self.call(port, "GET", job_path + "/results")[0], 409)
            self.assertEqual(jobs.claim(), job["id"])
            self.assertIsNone(jobs.claim())
            jobs.finish(job["id"])
            self.assertEqual(self.call(port, "GET", job_path)[1]["state"], "succeeded")
            code, report, headers = self.call(port, "GET", job_path + "/results")
            self.assertEqual((code, report), (200, {
                "sample": True, "bytes": 6, "analysis": "not_performed",
            }))
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(self.call(port, "GET", job_path + "/results", auth=self.other)[0], 404)
            self.assertEqual(self.call(port, "DELETE", path)[0], 200)
            self.assertEqual(self.call(port, "GET", job_path + "/results")[0], 409)

    def test_fetch_client_reopens_job_by_id_and_reads_synthetic_report(self):
        lost = set()
        lock = Lock()

        def drop(verb, target):
            with lock:
                if verb == "POST" and target == "/v1/jobs" and target not in lost:
                    lost.add(target)
                    return True
            return False

        def node(program, port, *args):
            run = subprocess.run(
                ["node", "--input-type=module", "-e", program, f"http://127.0.0.1:{port}",
                 self.owner, *args],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            return json.loads(run.stdout)

        submit = """
            import {startSyntheticJob} from './synthetic-http-client.mjs';
            const [base, identity, sha256, s1, s2] = process.argv.slice(1);
            const parts = [[97,98,99,100],[101,102]].map((values, i) => ({
                bytes: new Uint8Array(values), sha256: [s1,s2][i]
            }));
            console.log(JSON.stringify(await startSyntheticJob({
                base, identity, sha256, parts, key: 'one-synthetic-job'
            })));
        """
        reopen = """
            import {syntheticJobAccess} from './synthetic-http-client.mjs';
            const [base, identity, jobId] = process.argv.slice(1);
            const job = syntheticJobAccess({base, identity, jobId});
            console.log(JSON.stringify({status: await job.status(), report: await job.report()}));
        """
        jobs = SyntheticJobs(DurableUploadSandbox(self.path))
        with self.server(drop, jobs=jobs) as port:
            job = node(submit, port, self.sha, digest(self.first), digest(self.second))
            self.assertEqual(job["state"], "queued")
            self.assertEqual(lost, {"/v1/jobs"})
        jobs = SyntheticJobs(DurableUploadSandbox(self.path))
        self.assertEqual(jobs.claim(), job["id"])
        self.assertIsNone(jobs.claim())
        jobs.finish(job["id"])
        with self.server(jobs=jobs) as port:
            result = node(reopen, port, job["id"])
        self.assertEqual(result["status"], {**job, "state": "succeeded"})
        self.assertEqual(result["report"], {"sample": True, "bytes": 6, "analysis": "not_performed"})

    def test_disconnect_resume_after_server_reopens_database(self):
        with self.server(lambda method, path: method == "PUT") as port:
            path, token = self.start(port)
            with self.assertRaises(http.client.RemoteDisconnected):
                self.put(port, path, token, 1, self.first)
        with self.server() as port:
            code, status, _ = self.call(port, "GET", path)
            self.assertEqual((code, status["confirmed"], status["received_bytes"]), (200, [1], 4))
            self.assertNotIn("upload_token", status)
            self.assertEqual(self.put(port, path, token, 2, self.second)[0], 204)
            completed = self.call(port, "POST", path + "/complete", {"sha256": self.sha})
            self.assertEqual((completed[0], completed[1]["state"]), (200, "quarantined"))

    def test_cancel_is_terminal_across_http_requests_and_database_reopen(self):
        with self.server() as port:
            path, token = self.start(port)
            self.assertEqual(self.put(port, path, token, 1, self.first)[0], 204)
            self.assertEqual(self.call(port, "DELETE", path)[1]["state"], "cancelled")
        with self.server() as port:
            self.assertEqual(self.put(port, path, token, 2, self.second)[0], 409)
            self.assertEqual(self.call(port, "POST", path + "/complete", {"sha256": self.sha})[0],
                             409)
            code, status, _ = self.call(port, "GET", path)
            self.assertEqual((code, status["state"], status["confirmed"], status["received_bytes"]),
                             (200, "cancelled", [], 0))

    def test_connection_lost_mid_part_does_not_confirm_partial_bytes(self):
        with self.server() as port:
            path, token = self.start(port)
            headers = (
                f"PUT {path}/parts/1 HTTP/1.1\r\n"
                "Host: 127.0.0.1\r\n"
                f"Authorization: {self.owner}\r\n"
                f"Upload-Token: {token}\r\n"
                f"X-Chunk-SHA256: {digest(self.first)}\r\n"
                "Content-Length: 4\r\nConnection: close\r\n\r\n"
            ).encode("ascii")
            with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
                conn.sendall(headers + self.first[:2])
                conn.shutdown(socket.SHUT_WR)
                with http.client.HTTPResponse(conn) as parsed:
                    parsed.begin()
                    self.assertEqual(parsed.status, 400)
                    self.assertEqual(json.loads(parsed.read())["code"], "incomplete_body")
            response = self.call(port, "GET", path)[1]
            self.assertEqual((response["confirmed"], response["received_bytes"]), ([], 0))
            self.assertEqual(self.put(port, path, token, 1, self.first)[0], 204)

    def test_scope_size_and_conflicting_replay(self):
        with self.server() as port:
            path, token = self.start(port)
            self.assertEqual(self.call(port, "GET", path, auth="")[0], 401)
            missing = self.call(port, "GET", "/v1/uploads/" + "x" * 43)
            other = self.call(port, "GET", path, auth=self.other)
            self.assertEqual(other[:2], missing[:2])
            self.assertEqual(other[2]["Content-Type"], "application/problem+json")
            self.assertEqual(self.call(port, "DELETE", path, auth=self.other)[0], 404)
            self.assertEqual(self.put(port, path, token, 1, b"abcde")[0], 413)
            self.assertEqual(self.put(port, path, "z" * 43, 1, self.first)[0], 403)
            self.assertEqual(self.put(port, path, token, 1, self.first)[0], 204)
            self.assertEqual(self.put(port, path, token, 1, self.first)[0], 204)
            self.assertEqual(self.put(port, path, token, 1, b"1234")[0], 409)
            self.assertEqual(self.put(port, path, token, 2, self.second)[0], 204)
            self.assertEqual(self.call(port, "POST", path + "/complete", {"sha256": self.sha})[0],
                             200)

    def test_web_fetch_client_recovers_lost_part_and_completion_responses(self):
        trace, lost = [], set()
        lock = Lock()

        def drop(verb, target):
            suffix = target.rsplit("/", 1)[-1] if "/parts/" in target else (
                "complete" if target.endswith("/complete") else ""
            )
            key = (verb, suffix)
            with lock:
                trace.append(key)
                if key in {("PUT", "1"), ("POST", "complete")} and key not in lost:
                    lost.add(key)
                    return True
            return False

        program = """
            import {uploadSynthetic} from './synthetic-http-client.mjs';
            const chunks = [new Uint8Array([97,98,99,100]), new Uint8Array([101,102])];
            const [base, identity, sha256, s1, s2] = process.argv.slice(1);
            const parts = chunks.map((bytes, i) => ({bytes, sha256: [s1,s2][i]}));
            console.log(JSON.stringify(await uploadSynthetic({base, identity, parts, sha256})));
        """
        with self.server(drop) as port:
            run = subprocess.run(
                ["node", "--input-type=module", "-e", program, f"http://127.0.0.1:{port}",
                 self.owner, self.sha, digest(self.first), digest(self.second)],
                capture_output=True, text=True, timeout=15, check=False,
            )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), {
            "state": "quarantined", "confirmed": [1, 2], "received_bytes": 6, "chunk_size": 4,
        })
        self.assertEqual(trace, [
            ("POST", ""), ("PUT", "1"), ("GET", ""), ("PUT", "2"),
            ("POST", "complete"), ("POST", "complete"),
        ])


if __name__ == "__main__":
    unittest.main()
