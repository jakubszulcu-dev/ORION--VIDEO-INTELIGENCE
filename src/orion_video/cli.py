"""Command-line entry point for offline media inspection."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .captions import parse_caption_file
from .media import MediaToolError, extract_frames, probe_media


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="orion-video")
    commands = parser.add_subparsers(dest="command", required=True)

    probe = commands.add_parser("probe", help="Inspect a local media file using ffprobe")
    probe.add_argument("video")

    frames = commands.add_parser("frames", help="Extract timestamped frames from a local video")
    frames.add_argument("video")
    frames.add_argument("--output", default="orion-frames")
    frames.add_argument("--interval", type=float, default=10.0)
    frames.add_argument("--max-frames", type=int, default=120)

    captions = commands.add_parser("captions", help="Parse a local SRT or WebVTT file")
    captions.add_argument("file")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "probe":
            result = asdict(probe_media(args.video))
        elif args.command == "frames":
            result = [asdict(item) for item in extract_frames(
                args.video, args.output, args.interval, args.max_frames
            )]
        else:
            result = [asdict(item) for item in parse_caption_file(args.file)]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (MediaToolError, OSError, ValueError) as exc:
        raise SystemExit(f"orion-video: error: {exc}") from exc


if __name__ == "__main__":
    raise SystemExit(main())
