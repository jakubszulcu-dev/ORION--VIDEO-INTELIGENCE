import io
import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from orion_video.media import (
    MediaToolError,
    _run_ffmpeg_bounded,
    _run_ffprobe_bounded,
    extract_frames,
    probe_media,
)
from orion_video.models import MediaInfo


@pytest.mark.parametrize("interval", [0, -1, float("nan"), float("inf")])
def test_reject_invalid_frame_interval(tmp_path, interval):
    with pytest.raises(ValueError):
        extract_frames("not-used.mp4", tmp_path, interval_seconds=interval)


@pytest.mark.parametrize("max_frames", [0, -1, 1001])
def test_reject_invalid_frame_limit(tmp_path, max_frames):
    with pytest.raises(ValueError):
        extract_frames("not-used.mp4", tmp_path, max_frames=max_frames)


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_reject_invalid_timeout_before_probing(tmp_path, timeout):
    with patch("orion_video.media.probe_media") as probe, pytest.raises(ValueError):
        extract_frames("not-used.mp4", tmp_path, timeout_seconds=timeout)
    probe.assert_not_called()


def test_extraction_uses_one_process_and_fresh_run_directory(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    info = MediaInfo(str(source), 21.0, 640, 480, "h264", None)

    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.stderr = io.BytesIO(b"pts_time:0 pts_time:10 pts_time:20")

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    def fake_popen(command, **kwargs):
        pattern = Path(command[-1])
        for index in range(3):
            (pattern.parent / f"frame_{index:04d}.jpg").write_bytes(b"frame")
        return FakeProcess(command, **kwargs)

    with (
        patch("orion_video.media.probe_media", return_value=info),
        patch("orion_video.media._tool", return_value="/usr/bin/ffmpeg"),
        patch("orion_video.media.subprocess.Popen", side_effect=fake_popen) as popen,
    ):
        result = extract_frames(source, tmp_path / "out", interval_seconds=10)

    assert len(result) == 3
    assert [item.timestamp_seconds for item in result] == [0, 10, 20]
    assert len({Path(item.path).parent for item in result}) == 1
    assert Path(result[0].path).parent.name.startswith("orion-run-")
    assert popen.call_count == 1
    assert popen.call_args.kwargs["shell"] is False
    assert "-n" in popen.call_args.args[0]
    assert popen.call_args.args[0][popen.call_args.args[0].index("-protocol_whitelist") + 1] == "file"

def test_rejects_video_over_duration_limit(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    info = MediaInfo(str(source), 6 * 60 * 60 + 1, 640, 480, "h264", None)
    with (
        patch("orion_video.media.probe_media", return_value=info),
        pytest.raises(MediaToolError, match="six-hour"),
    ):
        extract_frames(source, tmp_path / "out")


def test_rejects_successful_ffmpeg_run_without_timestamped_frames(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    info = MediaInfo(str(source), 3.0, 320, 240, "h264", None)

    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.stderr = io.BytesIO(b"")

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    with (
        patch("orion_video.media.probe_media", return_value=info),
        patch("orion_video.media._tool", return_value="/usr/bin/ffmpeg"),
        patch("orion_video.media.subprocess.Popen", side_effect=FakeProcess),
        pytest.raises(MediaToolError, match="did not produce"),
    ):
        extract_frames(source, tmp_path / "out", interval_seconds=1)

def test_probe_uses_restricted_protocols_and_limited_metadata(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    payload = {"streams": [], "format": {"duration": "12.5"}}
    with (
        patch("orion_video.media._tool", return_value="/usr/bin/ffprobe"),
        patch(
            "orion_video.media._run_ffprobe_bounded",
            return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(payload), stderr=""
            ),
        ) as run,
    ):
        result = probe_media(source)

    command = run.call_args.args[0]
    assert command[command.index("-protocol_whitelist") + 1] == "file"
    assert "-show_entries" in command
    assert result.duration_seconds == 12.5


def test_total_extraction_timeout_includes_probe_time(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    info = MediaInfo(str(source), 21.0, 640, 480, "h264", None)

    with (
        patch("orion_video.media.time.monotonic", side_effect=[100.0, 106.0]),
        patch("orion_video.media.probe_media", return_value=info) as probe,
        patch("orion_video.media.subprocess.Popen") as run,
        pytest.raises(MediaToolError, match="probing exhausted"),
    ):
        extract_frames(source, tmp_path / "out", timeout_seconds=5)

    probe.assert_called_once_with(source, timeout_seconds=5)
    run.assert_not_called()


def test_failed_extraction_removes_only_its_run_directory(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    output = tmp_path / "out"
    output.mkdir()
    user_file = output / "keep.txt"
    user_file.write_text("user data", encoding="utf-8")
    info = MediaInfo(str(source), 21.0, 640, 480, "h264", None)

    class FakeProcess:
        returncode = 1

        def __init__(self, command, **kwargs):
            self.stderr = io.BytesIO(b"ffmpeg failed")

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    with (
        patch("orion_video.media.probe_media", return_value=info),
        patch("orion_video.media._tool", return_value="/usr/bin/ffmpeg"),
        patch("orion_video.media.subprocess.Popen", side_effect=FakeProcess),
        pytest.raises(MediaToolError, match="ffmpeg frame extraction failed"),
    ):
        extract_frames(source, output, interval_seconds=10)

    assert user_file.read_text(encoding="utf-8") == "user data"
    assert list(output.glob("orion-run-*")) == []

def test_probe_rejects_input_file_over_size_limit(tmp_path):
    source = tmp_path / "oversized.mp4"
    source.write_bytes(b"x")
    with (
        patch("orion_video.media.MAX_INPUT_FILE_BYTES", 0),
        patch("orion_video.media._tool") as tool,
        pytest.raises(MediaToolError, match="2 GiB"),
    ):
        probe_media(source)
    tool.assert_not_called()


@pytest.mark.parametrize("width,height", [(7681, 4320), (100000, 100000), (0, 100)])
def test_probe_rejects_oversized_or_invalid_video_dimensions(tmp_path, width, height):
    source = tmp_path / "input.mp4"
    source.touch()
    payload = {"streams": [{"codec_type": "video", "width": width, "height": height}]}
    with (
        patch("orion_video.media._tool", return_value="/usr/bin/ffprobe"),
        patch(
            "orion_video.media._run_ffprobe_bounded",
            return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(payload), stderr=""
            ),
        ),
        pytest.raises(MediaToolError),
    ):
        probe_media(source)


def test_probe_accepts_video_at_pixel_limit(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    payload = {"streams": [{"codec_type": "video", "width": 7680, "height": 4320}]}
    with (
        patch("orion_video.media._tool", return_value="/usr/bin/ffprobe"),
        patch(
            "orion_video.media._run_ffprobe_bounded",
            return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(payload), stderr=""
            ),
        ),
    ):
        result = probe_media(source)
    assert result.width == 7680
    assert result.height == 4320



def test_probe_rejects_oversized_secondary_video_stream(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    payload = {
        "streams": [
            {"codec_type": "video", "width": 1280, "height": 720},
            {"codec_type": "video", "width": 7681, "height": 4320},
        ]
    }
    with (
        patch("orion_video.media._tool", return_value="/usr/bin/ffprobe"),
        patch(
            "orion_video.media._run_ffprobe_bounded",
            return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(payload), stderr=""
            ),
        ),
        pytest.raises(MediaToolError, match="A video stream exceeds"),
    ):
        probe_media(source)



@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"streams": None},
        {"streams": [None]},
        {"streams": [], "format": []},
    ],
)
def test_probe_rejects_malformed_metadata_structure(tmp_path, payload):
    source = tmp_path / "input.mp4"
    source.touch()
    with (
        patch("orion_video.media._tool", return_value="/usr/bin/ffprobe"),
        patch(
            "orion_video.media._run_ffprobe_bounded",
            return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(payload), stderr=""
            ),
        ),
        pytest.raises(MediaToolError, match="invalid"),
    ):
        probe_media(source)



def test_frame_output_limit_is_enforced_during_ffmpeg_run(tmp_path):
    source = tmp_path / "input.mp4"
    source.touch()
    info = MediaInfo(str(source), 2.0, 320, 240, "h264", None)

    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.stderr = io.BytesIO(b"")

        def poll(self):
            return None

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    def fake_popen(command, **kwargs):
        output = Path(command[-1]).parent / "frame_0000.jpg"
        output.write_bytes(b"12345")
        return FakeProcess(command, **kwargs)

    with (
        patch("orion_video.media.probe_media", return_value=info),
        patch("orion_video.media._tool", return_value="/usr/bin/ffmpeg"),
        patch("orion_video.media.MAX_FRAME_OUTPUT_BYTES", 4),
        patch("orion_video.media.subprocess.Popen", side_effect=fake_popen),
        pytest.raises(MediaToolError, match="512 MiB output limit"),
    ):
        extract_frames(source, tmp_path / "out", interval_seconds=1)


def test_ffmpeg_stderr_limit_is_enforced(tmp_path):
    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.stderr = io.BytesIO(b"123456")

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    with (
        patch("orion_video.media.MAX_FFMPEG_STDERR_BYTES", 4),
        patch("orion_video.media.subprocess.Popen", side_effect=FakeProcess),
        pytest.raises(MediaToolError, match="diagnostic output exceeds"),
    ):
        _run_ffmpeg_bounded(["ffmpeg"], tmp_path, 5)



def test_ffprobe_stdout_limit_is_enforced(tmp_path):
    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.stdout = io.BytesIO(b"123456")
            self.stderr = io.BytesIO(b"")

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    with (
        patch("orion_video.media.MAX_FFPROBE_STDOUT_BYTES", 4),
        patch("orion_video.media.subprocess.Popen", side_effect=FakeProcess),
        pytest.raises(MediaToolError, match="metadata output exceeds"),
    ):
        _run_ffprobe_bounded(["ffprobe"], 5)


def test_ffprobe_stderr_limit_is_enforced(tmp_path):
    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.stdout = io.BytesIO(b"{}")
            self.stderr = io.BytesIO(b"123456")

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    with (
        patch("orion_video.media.MAX_FFPROBE_STDERR_BYTES", 4),
        patch("orion_video.media.subprocess.Popen", side_effect=FakeProcess),
        pytest.raises(MediaToolError, match="diagnostic output exceeds"),
    ):
        from orion_video.media import _run_ffprobe_bounded

        _run_ffprobe_bounded(["ffprobe"], 5)
