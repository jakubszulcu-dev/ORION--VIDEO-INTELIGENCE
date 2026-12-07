import os
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from orion_video.fedora_readiness import check_selinux_mode, host_readiness
from orion_video.oci_preflight import HostPreflight, WorkerPreflightError

MODULE = "orion_video.fedora_readiness"


class FedoraReadinessTests(unittest.TestCase):
    def test_require_exact_enforcing_mode(self):
        for mode in ("Enforcing", "Permissive", "Disabled", ""):
            with (
                self.subTest(mode=mode),
                patch(f"{MODULE}.Path.is_file", return_value=True),
                patch(f"{MODULE}.subprocess.run", return_value=SimpleNamespace(stdout=mode)),
            ):
                if mode == "Enforcing":
                    check_selinux_mode()
                else:
                    with self.assertRaises(WorkerPreflightError):
                        check_selinux_mode()

    def test_fail_closed_missing_or_timed_out_getenforce(self):
        with (
            patch(f"{MODULE}.Path.is_file", return_value=False),
            self.assertRaisesRegex(WorkerPreflightError, "unavailable"),
        ):
            check_selinux_mode()
        with (
            patch(f"{MODULE}.Path.is_file", return_value=True),
            patch(f"{MODULE}.subprocess.run", side_effect=subprocess.TimeoutExpired("getenforce", 3)),
            self.assertRaisesRegex(WorkerPreflightError, "failed"),
        ):
            check_selinux_mode()

    def test_require_unprivileged_account_and_x86_64(self):
        with (
            patch(f"{MODULE}.sys.platform", "linux"),
            patch(f"{MODULE}.os.geteuid", return_value=0),
            self.assertRaisesRegex(WorkerPreflightError, "regular user"),
        ):
            host_readiness()
        with (
            patch(f"{MODULE}.sys.platform", "linux"),
            patch(f"{MODULE}.os.geteuid", return_value=1000),
            patch(f"{MODULE}.os.uname", return_value=SimpleNamespace(machine="aarch64")),
            self.assertRaisesRegex(WorkerPreflightError, "requires x86_64"),
        ):
            host_readiness()

    @unittest.skipUnless(hasattr(os, "uname"), "Linux host checks")
    def test_podman_must_report_selinux_and_result_cannot_claim_isolation(self):
        with (
            patch(f"{MODULE}.sys.platform", "linux"),
            patch(f"{MODULE}.os.geteuid", return_value=1000),
            patch(f"{MODULE}.os.uname", return_value=SimpleNamespace(machine="x86_64")),
            patch(f"{MODULE}.check_selinux_mode"),
            patch(f"{MODULE}.preflight_local_host") as preflight,
        ):
            preflight.return_value = HostPreflight("5.1.0", ("apparmor",))
            with self.assertRaisesRegex(WorkerPreflightError, "SELinux support"):
                host_readiness()
            preflight.return_value = HostPreflight("5.1.0", ("selinux",))
            self.assertEqual(host_readiness()["container_isolation"], "not tested")
