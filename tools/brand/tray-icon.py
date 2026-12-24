"""Builds plugin/app/icons/tray.ico, the Windows tray icon, from assets/brand/icon-static.svg.
    python3 tools/brand/tray-icon.py        (needs Google Chrome, macOS)
Chrome draws the SVG at each size; the .ico holds those PNGs (16, 20, 24, 32, 40, 48, 64 px: the sizes Windows
asks for at 100-400 % display scaling)."""
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SIZES = [16, 20, 24, 32, 40, 48, 64]

svg = (ROOT / "assets/brand/icon-static.svg").read_text(encoding="utf-8")
pngs = []
with tempfile.TemporaryDirectory() as tmp:
    for n in SIZES:
        page = Path(tmp, f"{n}.html")
        page.write_text(f"<style>html,body{{margin:0;background:transparent}}svg{{width:{n}px;height:{n}px;display:block}}</style>{svg}", encoding="utf-8")
        out = Path(tmp, f"{n}.png")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile", "--hide-scrollbars",
                        f"--window-size={n},{n}", "--default-background-color=00000000", f"--screenshot={out}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        pngs.append((n, out.read_bytes()))

head = struct.pack("<HHH", 0, 1, len(pngs))
offset = 6 + 16 * len(pngs)
entries, data = b"", b""
for n, png in pngs:
    entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(png), offset + len(data))
    data += png
dest = ROOT / "plugin/app/icons/tray.ico"
dest.write_bytes(head + entries + data)
print(f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size} bytes, sizes {SIZES})")
