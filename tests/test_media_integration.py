import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from orion_video.media import MediaToolError, extract_frames, probe_media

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


@pytest.mark.skipif(not TOOLS_AVAILABLE, reason="FFmpeg and FFprobe are required")
def test_local_playlist_cannot_trigger_network_fetch(tmp_path):
    class CountingHandler(BaseHTTPRequestHandler):
        requests = 0

        def do_GET(self):
            type(self).requests += 1
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"not a media segment")

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), CountingHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    manifest = tmp_path / "hostile.m3u8"
    manifest.write_text(
        "#EXTM3U\n#EXTINF:1.0,\n"
        f"http://127.0.0.1:{server.server_port}/segment.ts\n"
        "#EXT-X-ENDLIST\n",
        encoding="utf-8",
    )
    try:
        try:
            probe_media(manifest, timeout_seconds=5)
        except MediaToolError:
            pass
        assert CountingHandler.requests == 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
