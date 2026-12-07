from io import BytesIO, StringIO

import pytest

from orion_video.oci_output import WorkerOutputError, collect_frame_stream


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "output"
    root.mkdir(mode=0o700)
    return root


def test_exact_output_limit_and_cleanup(root):
    with collect_frame_stream(BytesIO(b"data"), root, byte_limit=4) as output:
        assert output.read() == b"data"
    assert output.closed
    assert list(root.iterdir()) == []


@pytest.mark.parametrize(("stream", "error"), [
    (BytesIO(b"too long"), "byte budget"),
    (BytesIO(), "no frame"),
    (StringIO("text"), "binary"),
])
def test_bad_streams_never_yield_partial_output(root, stream, error):
    with pytest.raises(WorkerOutputError, match=error), collect_frame_stream(
        stream, root, byte_limit=4,
    ):
        pytest.fail("partial stream was exposed")
    assert list(root.iterdir()) == []


def test_byte_limit_holds_with_many_short_reads(root):
    class ShortReads(BytesIO):
        def read(self, size=-1):
            return super().read(min(1, size))

    with pytest.raises(WorkerOutputError, match="byte budget"), collect_frame_stream(
        ShortReads(b"12345"), root, byte_limit=4,
    ):
        pytest.fail("oversized stream was exposed")
    assert list(root.iterdir()) == []


def test_synthetic_ffmpeg_frame_stream(root):
    import shutil
    import subprocess

    from orion_video.oci_plan import plan_frame_stream
    from orion_video.oci_staging import stage_media

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("local FFmpeg unavailable")
    raw = b"YUV4MPEG2 W16 H16 F4:1 Ip A1:1 C420jpeg\n"
    raw += (b"FRAME\n" + bytes([16]) * 256 + bytes([128]) * 128) * 4
    image = "registry.invalid/orion/ci@sha256:" + "0" * 64
    with stage_media(BytesIO(raw), root) as media:
        plan = plan_frame_stream(image, media.source, interval_seconds=0.25, frame_count=4)
        args = [str(media.source) if arg == "/orion-input" else arg
                for arg in plan[plan.index(image) + 1:]]
        completed = subprocess.run(
            [ffmpeg, *args], check=True, capture_output=True, timeout=15,
        )
        with collect_frame_stream(BytesIO(completed.stdout), root, byte_limit=4096) as result:
            output = result.read()
            assert output.count(b"Content-type: image/jpeg\r\n") == 4
            assert output.startswith(b"--orion-frame\r\n")
        with pytest.raises(WorkerOutputError, match="byte budget"), collect_frame_stream(
            BytesIO(completed.stdout), root, byte_limit=len(completed.stdout) - 1,
        ):
            pytest.fail("an oversized FFmpeg stream was exposed")
