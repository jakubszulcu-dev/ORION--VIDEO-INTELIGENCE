"""Fedora-only two-container SELinux diagnostic using generated text markers."""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import uuid
from contextlib import ExitStack
from pathlib import Path
from subprocess import CompletedProcess, SubprocessError

from orion_video.fedora_readiness import host_readiness
from orion_video.oci_plan import plan_probe
from scripts.oci_smoke import _PLACEHOLDER, podman, private_synthetic_binds, require

_PEER = "/orion-peer"
_MARKERS = ("ORION generated fixture A\n", "ORION generated fixture B\n")


def categories(label: str, expected_type: str) -> frozenset[int]:
    match = re.fullmatch(r"[^:\n]+:[^:\n]+:([a-z_]+):s0:c([0-9]{1,4}),c([0-9]{1,4})",
                         label.strip("\x00\n "))
    if match is None or match[1] != expected_type:
        raise RuntimeError(f"No private MCS pair observed for {expected_type}.")
    pair = frozenset((int(match[2]), int(match[3])))
    require(len(pair) == 2, "Expected two distinct MCS categories.")
    return pair


def verify_pair(
    processes: tuple[str, str], files: tuple[str, str],
) -> None:
    a, b = (categories(label, "container_t") for label in processes)
    fa, fb = (categories(label, "container_file_t") for label in files)
    require(a != b, "The two live containers share an MCS label.")
    require((a, b) == (fa, fb), "Private file labels do not match their own containers.")


def require_peer_denial(result: CompletedProcess[str]) -> None:
    require(
        result.returncode == 1 and not result.stdout
        and result.stderr.strip() in {
            f"/usr/bin/cat: {_PEER}: Permission denied", f"cat: {_PEER}: Permission denied",
        },
        "Peer read did not return a confirmed permission denial.",
    )


def create_args(root: Path, own: Path, peer: Path, image_id: str, name: str) -> list[str]:
    # Validate both temporary paths through the existing root/file checks. The peer
    # diagnostic bind is deliberately read-only and never requests relabeling.
    own_plan = private_synthetic_binds(
        plan_probe(_PLACEHOLDER, own), root=root, source=own,
    )
    private_synthetic_binds(plan_probe(_PLACEHOLDER, peer), root=root, source=peer)
    require(own != peer, "Separate input files are required.")
    entry = own_plan.index("--entrypoint=/usr/bin/ffprobe")
    return [
        "create", "--name", name, *own_plan[3:entry],
        "--mount", f"type=bind,src={peer},dst={_PEER},ro=true,bind-nonrecursive",
        "--entrypoint=/usr/bin/sleep", image_id, "120",
    ]


def cleanup(name: str) -> None:
    if podman("container", "exists", name, check=False).returncode == 0:
        podman("rm", "--force", "--time", "0", name)
    require(podman("container", "exists", name, check=False).returncode == 1,
            "Could not confirm removal of a diagnostic container.")


def run_pair(root: Path, image_id: str) -> None:
    files = (root / "fixture-a.txt", root / "fixture-b.txt")
    for path, data in zip(files, _MARKERS, strict=True):
        path.write_text(data, encoding="ascii")
        path.chmod(0o600)
    names = tuple("orion-mcs-" + uuid.uuid4().hex for _ in files)
    with ExitStack() as cleanup_stack:
        for i, name in enumerate(names):
            cleanup_stack.callback(cleanup, name)
            podman(*create_args(root, files[i], files[1 - i], image_id, name))
        for name in names:
            podman("start", name)

        labels = tuple(podman("exec", name, "/usr/bin/cat", "/proc/self/attr/current").stdout
                       for name in names)
        contexts = tuple(os.getxattr(path, "security.selinux").decode("ascii") for path in files)
        verify_pair(labels, contexts)
        for i, name in enumerate(names):
            own = podman("exec", name, "/usr/bin/cat", "/orion-input").stdout
            require(own == _MARKERS[i], "Container could not read its own generated marker.")
            # No shell and no changes to privileges or security opts.
            peer = podman("exec", "--env", "LC_ALL=C", name, "/usr/bin/cat", _PEER, check=False)
            require_peer_denial(peer)
    print("PASS: distinct MCS labels; each container read only its own marker; both removed.")


def main(iidfile: Path) -> int:
    try:
        host_readiness()
        image_id = iidfile.read_text(encoding="ascii").strip()
        require(bool(re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", image_id)), "Invalid local image ID.")
        with tempfile.TemporaryDirectory(prefix="orion-mcs-") as directory:
            run_pair(Path(directory), image_id)
    except (RuntimeError, OSError, SubprocessError, ValueError) as exc:
        print(f"ORION MCS not verified: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iidfile", type=Path, help="Local candidate image ID file from Podman build")
    raise SystemExit(main(parser.parse_args().iidfile))
