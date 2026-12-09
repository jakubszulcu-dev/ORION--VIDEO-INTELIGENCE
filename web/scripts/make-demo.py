"""Regenerate the bundled 24-second silent fixture using Pillow and FFmpeg."""
import base64
import io
import subprocess
import tempfile
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

out = Path(__file__).resolve().parents[1] / "src" / "demo.mjs"
font = ImageFont.truetype("DejaVuSans-Bold.ttf", 43)
small = ImageFont.truetype("DejaVuSansMono.ttf", 13)
palettes = [
    ("#c9eee1", "#77ae9c", "#143a30"),
    ("#e5d7f0", "#ac93bf", "#38253e"),
    ("#f0dec6", "#bc9a75", "#472f18"),
]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    for i, (bg, accent, fg) in enumerate(palettes):
        im = Image.new("RGB", (384, 216), bg)
        draw = ImageDraw.Draw(im)
        for x in range(0, 384, 24):
            for y in range(0, 216, 24):
                draw.point((x, y), fill=fg)
        for radius in (32, 46, 60, 74):
            draw.ellipse((314-radius, 74-radius, 314+radius, 74+radius), outline=accent, width=2)
        draw.line((240, 74, 382, 74), fill=accent)
        draw.line((314, 0, 314, 147), fill=accent)
        draw.rectangle((0, 100, 383, 215), fill=bg)
        draw.text((20, 112), "ORION VIDEO", font=font, fill="#101810")
        draw.text((20, 185), f"SCENA 0{i+1}", font=small, fill=fg)
        im.save(path / f"{i}.png")
        if i == 0:
            thumb = io.BytesIO()
            im.resize((192, 108)).save(thumb, "JPEG", quality=58)
    mp4 = path / "demo.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-framerate", "1/8",
                    "-i", str(path / "%d.png"), "-t", "24", "-vf", "fps=2", "-an",
                    "-c:v", "libx264", "-threads", "1", "-profile:v", "baseline",
                    "-pix_fmt", "yuv420p", "-g", "48", "-crf", "33",
                    "-movflags", "+faststart", str(mp4)], check=True)
    def literal(content):
        return " +\n    ".join(repr(part) for part in wrap(base64.b64encode(content).decode(), 100))
    out.write_text("// Generated synthetic fixture. See scripts/make-demo.py.\n"
                   + "const clip =\n    " + literal(mp4.read_bytes()) + ";\n"
                   + "export const poster = 'data:image/jpeg;base64,' +\n    "
                   + literal(thumb.getvalue()) + ";\n"
                   + "export function demoFile() {\n"
                   + "    const bytes = Uint8Array.from(atob(clip), c => c.charCodeAt(0));\n"
                   + "    return new File([bytes], 'ORION-demo.mp4', { type: 'video/mp4' });\n}\n",
                   encoding="utf-8")
