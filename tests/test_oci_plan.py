from pathlib import Path

import pytest

from orion_video.oci_plan import WorkerPlanError, plan_frames, plan_probe

IMAGE = "registry.example/orion/media@sha256:" + "a" * 64


@pytest.fixture
def job(tmp_path):
    source = tmp_path / "input clip.mov"
    source.write_bytes(b"fixture")
    source.chmod(0o600)
    output = tmp_path / "run"
    output.mkdir(mode=0o700)
    return source, output


def test_probe_profile_and_host_mount(job):
    source, _ = job
    plan = plan_probe(IMAGE, source)
    assert plan[:3] == ["/usr/bin/podman", "--remote=false", "create"]
    assert {
        "--pull=never", "--network=none", "--read-only", "--read-only-tmpfs=false",
        "--image-volume=ignore", "--http-proxy=false", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--no-healthcheck",
        "--pid=private", "--ipc=none", "--cgroupns=private", "--cgroups=enabled",
        "--cpus=2", "--memory=2g", "--memory-swap=2g", "--pids-limit=32",
        "--ulimit=nofile=256:256", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--user", "10001:10001", "keep-id:uid=10001,gid=10001",
    } <= set(plan)
    assert not any(
        flag.startswith(("--privileged", "--device", "--group-add", "--env"))
        or "unconfined" in flag
        for flag in plan
    )
    assert plan.count("--mount") == 1
    assert plan[plan.index("--mount") + 1] == (
        f"type=bind,src={source},dst=/orion-input,ro=true,bind-nonrecursive"
    )
    assert plan.index("--entrypoint=/usr/bin/ffprobe") == plan.index(IMAGE) - 1
    assert plan[-1] == "/orion-input"
    assert plan[plan.index("-protocol_whitelist") + 1] == "file"


def test_frames_have_only_one_writable_mount_and_fixed_output(job):
    source, output = job
    plan = plan_frames(IMAGE, source, output, interval_seconds=2, frame_count=5)
    assert plan.count("--mount") == 2
    assert f"type=bind,src={output},dst=/orion-output,ro=false,bind-nonrecursive" in plan
    assert plan.index("--entrypoint=/usr/bin/ffmpeg") == plan.index(IMAGE) - 1
    assert plan[plan.index("-vf") + 1] == "fps=0.500000000,showinfo"
    assert plan[plan.index("-frames:v") + 1] == "5"
    assert plan[-1] == "/orion-output/frame_%04d.jpg"
    assert plan[plan.index("-protocol_whitelist") + 1] == "file"


@pytest.mark.parametrize("image", [
    "registry.example/orion:latest",
    "orion@sha256:" + "a" * 64,
    IMAGE[:-1],
    IMAGE.upper(),
    IMAGE + "\n",
    " " + IMAGE,
    "https://" + IMAGE,
    "--privileged",
])
def test_reject_unsafe_image_reference(job, image):
    with pytest.raises(WorkerPlanError, match="SHA-256"):
        plan_probe(image, job[0])


@pytest.mark.parametrize("kind", [
    "link", "hardlink", "missing", "fifo", "public", "relative", "comma", "empty",
    "symlink-parent",
])
def test_reject_unsafe_input(job, kind):
    source, output = job
    if kind == "link":
        link = output / "link"
        link.symlink_to(source)
        source = link
    elif kind == "hardlink":
        (output / "link").hardlink_to(source)
    elif kind == "missing":
        source.unlink()
    elif kind == "fifo":
        import os

        source.unlink()
        os.mkfifo(source, mode=0o600)
    elif kind == "public":
        source.chmod(0o644)
    elif kind == "relative":
        source = Path(source.name)
    elif kind == "comma":
        source = source.rename(source.with_name("clip,src=x"))
    elif kind == "empty":
        source.write_bytes(b"")
    else:
        link = output / "parent"
        link.symlink_to(source.parent, target_is_directory=True)
        source = link / source.name
    with pytest.raises(WorkerPlanError):
        plan_probe(IMAGE, source)


@pytest.mark.parametrize("kind", ["file", "not-empty", "public", "symlink"])
def test_reject_unsafe_output(job, kind):
    source, output = job
    if kind == "file":
        output = source
    elif kind == "not-empty":
        (output / "old-frame.jpg").touch()
    elif kind == "public":
        output.chmod(0o755)
    else:
        link = output.with_name("alias")
        link.symlink_to(output, target_is_directory=True)
        output = link
    with pytest.raises(WorkerPlanError):
        plan_frames(IMAGE, source, output, interval_seconds=2, frame_count=5)


@pytest.mark.parametrize(("interval", "frames"), [
    (float("nan"), 1), (float("inf"), 1), (0, 1), (0.0001, 1), (21_601, 1),
    (1, 0), (1, 1001), (1, True), (1, 1.5),
])
def test_reject_unbounded_frame_parameters(job, interval, frames):
    with pytest.raises(WorkerPlanError):
        plan_frames(IMAGE, *job, interval_seconds=interval, frame_count=frames)


def test_frame_stream_has_no_writable_host_mount(job):
    from orion_video.oci_plan import plan_frame_stream

    source, output = job
    plan = plan_frame_stream(IMAGE, source, interval_seconds=1, frame_count=4)
    assert plan.count("--mount") == 1
    assert all(str(output) not in arg for arg in plan)
    assert plan[plan.index("--mount") + 1].endswith("ro=true,bind-nonrecursive")
    assert plan[-5:] == ["-f", "mpjpeg", "-boundary_tag", "orion-frame", "pipe:1"]
    assert plan[plan.index("-frames:v") + 1] == "4"
