import pytest

from orion_video.media import extract_frames


@pytest.mark.parametrize("interval", [0, -1, float("nan"), float("inf")])
def test_reject_invalid_frame_interval(tmp_path, interval):
    with pytest.raises(ValueError):
        extract_frames("not-used.mp4", tmp_path, interval_seconds=interval)


@pytest.mark.parametrize("max_frames", [0, -1, 1001])
def test_reject_invalid_frame_limit(tmp_path, max_frames):
    with pytest.raises(ValueError):
        extract_frames("not-used.mp4", tmp_path, max_frames=max_frames)
