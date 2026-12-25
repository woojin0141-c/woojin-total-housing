from __future__ import annotations

import argparse
import http.server
import socketserver
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

RENDER3D_DIR = Path(__file__).resolve().parent


def start_local_server(directory: Path) -> tuple[socketserver.TCPServer, int]:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    return httpd, port


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", default="baseboard_return_3d.html")
    parser.add_argument("--mode", choices=["qa9", "full"], default="qa9")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--duration", type=float, default=24.0)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    httpd, port = start_local_server(RENDER3D_DIR)
    url = f"http://127.0.0.1:{port}/{args.html}"

    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--use-gl=angle",
                "--use-angle=d3d11",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ],
        )
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page.on("pageerror", lambda e: print("[PAGEERROR]", e))
        page.on("console", lambda m: print("[CONSOLE]", m.type, m.text) if m.type == "error" else None)
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_function("window.__READY__ === true", timeout=30000)

        if args.mode == "qa9":
            ts = [1.4, 4.8, 6.8, 8.8, 10.6, 13.6, 15.6, 17.8, 22.4]
            sheet = Image.new("RGB", (360 * 3, 640 * 3), (18, 20, 24))
            draw = ImageDraw.Draw(sheet)
            for idx, ts_val in enumerate(ts):
                page.evaluate(f"window.renderAt({ts_val:.4f})")
                fp = out_dir / f"qa_{idx:02d}.png"
                page.screenshot(path=str(fp), type="png")
                im = Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
                x0, y0 = (idx % 3) * 360, (idx // 3) * 640
                sheet.paste(im, (x0, y0))
                draw.rectangle([x0 + 8, y0 + 8, x0 + 96, y0 + 36], fill=(0, 0, 0))
                draw.text((x0 + 16, y0 + 14), f"{ts_val:.1f}s", fill=(255, 230, 80))
            sp = out_dir / "stage2_3d_geometry_qa9.jpg"
            sheet.save(sp, quality=92)
            print(f"QA9 complete in {time.time() - t0:.1f}s -> {sp}")
        else:
            n_frames = int(round(args.duration * args.fps))
            frames_dir = out_dir / "frames"
            frames_dir.mkdir(exist_ok=True)
            for idx in range(n_frames):
                ts_val = idx / args.fps
                page.evaluate(f"window.renderAt({ts_val:.5f})")
                fp = frames_dir / f"f_{idx:05d}.jpg"
                page.screenshot(path=str(fp), type="jpeg", quality=94)
                if idx % 90 == 0 or idx == n_frames - 1:
                    print(f"  Rendered {idx + 1}/{n_frames} ({ts_val:.1f}s) [{time.time() - t0:.1f}s]")
            print(f"ALL {n_frames} 3D frames rendered in {time.time() - t0:.1f}s!")

        browser.close()
    httpd.shutdown()


if __name__ == "__main__":
    main()
