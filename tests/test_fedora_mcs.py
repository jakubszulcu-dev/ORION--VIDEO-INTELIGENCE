import unittest
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orion_video.oci_preflight import WorkerPreflightError
from orion_video.selinux_label import parse_private_categories
from scripts.fedora_mcs import (
    create_args,
    main,
    require_peer_denial,
    run_pair,
    verify_pair,
)


class TestFedoraMcs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.alpha, self.beta = self.root / "a.txt", self.root / "b.txt"
        for path in (self.alpha, self.beta):
            path.write_bytes(b"synthetic only")
            path.chmod(0o600)

    def test_only_own_bind_has_private_relabel(self):
        args = create_args(self.root, self.alpha, self.beta, "a" * 64, "diagnostic")
        mounts = [args[i + 1] for i, value in enumerate(args) if value == "--mount"]
        self.assertEqual(len(mounts), 2)
        self.assertIn(f"src={self.alpha},dst=/orion-input,ro=true", mounts[0])
        self.assertTrue(mounts[0].endswith(",relabel=private"))
        self.assertIn(f"src={self.beta},dst=/orion-peer,ro=true", mounts[1])
        self.assertNotIn("relabel", mounts[1])
        self.assertIn("--network=none", args)

    def test_mcs_pairs_must_differ_and_match_their_own_fixture(self):
        a = "system_u:system_r:container_t:s0:c3,c9"
        b = "system_u:system_r:container_t:s0:c7,c9"
        fa = "system_u:object_r:container_file_t:s0:c9,c3\x00"
        fb = "system_u:object_r:container_file_t:s0:c7,c9"
        verify_pair((a, b), (fa, fb))
        with self.assertRaisesRegex(RuntimeError, "share"):
            verify_pair((a, a), (fa, fa))
        with self.assertRaisesRegex(RuntimeError, "do not match"):
            verify_pair((a, b), (fb, fa))
        with self.assertRaisesRegex(RuntimeError, "private MCS"):
            parse_private_categories("system_u:system_r:container_t:s0", "container_t")

    def test_missing_peer_or_runtime_failure_cannot_pass_as_denial(self):
        require_peer_denial(CompletedProcess([], 1, "", "cat: /orion-peer: Permission denied\n"))
        for code, output, error in (
            (1, "", "cat: /orion-peer: No such file or directory"),
            (125, "", "cat: /orion-peer: Permission denied"),
            (0, "peer bytes", ""),
        ):
            with self.subTest(code=code, error=error), self.assertRaisesRegex(RuntimeError, "denial"):
                require_peer_denial(CompletedProcess([], code, output, error))

    def test_missing_readiness_stops_before_touching_candidate_or_podman(self):
        with (
            patch(
                "scripts.fedora_mcs.host_readiness", side_effect=WorkerPreflightError("not ready"),
            ),
            patch("scripts.fedora_mcs.podman") as podman,
            patch("sys.stderr"),
        ):
            self.assertEqual(main(self.root / "missing.iid"), 1)
        podman.assert_not_called()

    def test_second_create_failure_attempts_both_cleanups(self):
        with (
            patch("scripts.fedora_mcs.podman", side_effect=[None, RuntimeError("create failed")]),
            patch("scripts.fedora_mcs.cleanup") as cleanup,
            self.assertRaisesRegex(RuntimeError, "create failed"),
        ):
            run_pair(self.root, "a" * 64)
        self.assertEqual(cleanup.call_count, 2)
        self.assertNotEqual(cleanup.call_args_list[0], cleanup.call_args_list[1])
