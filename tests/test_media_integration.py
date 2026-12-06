import shutil
import subprocess
from pathlib import Path

from orion_video.media import extract_frames, probe_media

import pytest


TOOLS_AVAILABLE = shutil.which("ffmpeg") and shutil.which("ffprobe")


@pytest.mark.skipif(not TOOLS_AVAILABLE, reason="FFmpeg and FFprobe are required")
def test_synthetic_video_probe_and_frame_extraction(tmp_path):
    source = tmp_path / "synthetic.mp4"
    subprocess.run(
        [
            shutil.which("ffmpeg"),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=320x240:rate=1",
            "-t",
            "3",
            "-pix_fmt",
            "yuv420p",
            "-y",
            str(source),
        ],
        check=True,
        capture_output=True,
        timeout=30,
        shell=False,
    )

    info = probe_media(source)
    assert info.duration_seconds is not None
    assert 2.5 <= info.duration_seconds <= 3.5
    assert info.width == 320
    assert info.height == 240

    frames = extract_frames(source, tmp_path / "frames", interval_seconds=1, max_frames=5)
    assert [frame.timestamp_seconds for frame in frames] == [0, 1, 2]
    assert all(Path(frame.path).is_file() for frame in frames)
