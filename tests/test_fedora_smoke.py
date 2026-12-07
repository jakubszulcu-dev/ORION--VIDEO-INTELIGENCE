import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orion_video.oci_plan import plan_frames, plan_probe
from orion_video.oci_preflight import WorkerPreflightError
from scripts.oci_smoke import _PLACEHOLDER, main, private_synthetic_binds


class TestFedoraSmoke(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.temp / "synthetic-root"
        self.root.mkdir(mode=0o700)
        self.source = self.root / "synthetic.y4m"
        self.source.write_bytes(b"synthetic test marker")
        self.source.chmod(0o600)
        self.output = self.root / "scratch"
        self.output.mkdir(mode=0o700)

    def plan(self):
        return plan_frames(
            _PLACEHOLDER, self.source, self.output, interval_seconds=1, frame_count=1,
        )

    def relabel(self, plan):
        return private_synthetic_binds(
            plan, root=self.root, source=self.source, output=self.output,
        )

    def test_only_known_binds_change(self):
        plan = self.plan()
        updated = self.relabel(plan)
        changed = [i for i, (a, b) in enumerate(zip(plan, updated, strict=True)) if a != b]
        self.assertEqual(len(changed), 2)
        for i in changed:
            self.assertEqual(plan[i - 1], "--mount")
            self.assertEqual(updated[i], plan[i] + ",relabel=private")
        self.assertFalse(any("relabel=" in item for item in plan))

    def test_refuses_foreign_input(self):
        unrelated = self.temp / "separate"
        unrelated.write_bytes(b"unrelated")
        unrelated.chmod(0o600)
        with self.assertRaisesRegex(RuntimeError, "outside"):
            private_synthetic_binds(
                plan_probe(_PLACEHOLDER, unrelated), root=self.root, source=unrelated,
            )

    def test_rechecks_private_input(self):
        plan = self.plan()
        self.source.chmod(0o644)
        with self.assertRaisesRegex(RuntimeError, "single private"):
            self.relabel(plan)
        self.source.chmod(0o600)
        alias = self.temp / "alias"
        os.link(self.source, alias)
        with self.assertRaisesRegex(RuntimeError, "single private"):
            self.relabel(plan)
        self.source.unlink()
        self.source.symlink_to(alias)
        with self.assertRaisesRegex(RuntimeError, "single private"):
            self.relabel(plan)

    def test_refuses_extra_mount(self):
        with self.assertRaisesRegex(RuntimeError, "Unexpected diagnostic bind"):
            plan = self.plan()
            plan.insert(3, "--volume=/host:/elsewhere")
            self.relabel(plan)

    def test_rechecks_empty_output_and_private_root(self):
        plan = self.plan()
        (self.output / "previous").touch()
        with self.assertRaisesRegex(RuntimeError, "empty generated output"):
            self.relabel(plan)
        self.root.chmod(0o750)
        try:
            with self.assertRaisesRegex(RuntimeError, "private, nonsymlink fixture"):
                self.relabel(plan)
        finally:
            self.root.chmod(0o700)

    def test_fedora_preflight_stops_before_touching_image_or_starting_container(self):
        with (
            patch("scripts.oci_smoke.host_readiness",
                  side_effect=WorkerPreflightError("No enforcing SELinux")),
            patch("scripts.oci_smoke.preflight_local_host") as preflight,
            patch("scripts.oci_smoke.run_container") as run,
        ):
            with self.assertRaisesRegex(WorkerPreflightError, "No enforcing SELinux"):
                main(self.temp / "missing.iid", fedora=True)
        preflight.assert_not_called()
        run.assert_not_called()
