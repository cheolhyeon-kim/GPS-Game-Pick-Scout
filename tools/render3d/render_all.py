"""Render the three.js character models with headless Chrome and save 24 PNGs (earlier 3D version, kept for reference).

Setup:  cd tools/render3d && npm install && pip install playwright && playwright install chromium
Usage:  python render_all.py [output folder] [key ...]   (default output: assets/characters, saved at 384×456)
"""
import asyncio
import base64
import http.server
import io
import json
import sys
import threading
from functools import partial
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / "assets" / "characters"
ONLY = sys.argv[2:]
CHROME = "/usr/bin/google-chrome"
COLORS = {"charger": "#FF6B5E", "explorer": "#B690F0", "adventurer": "#FF9F45", "strategist": "#7AA7FF",
          "builder": "#D9B27C", "chiller": "#6FD3A0", "racer": "#5CC8F5", "guildmaster": "#F5C84B"}


def serve() -> int:
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(HERE))
    handler.log_message = lambda *a: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_address[1]


async def main():
    port = serve()
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME if Path(CHROME).exists() else None, headless=True,
                                    args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        pg = await b.new_page(viewport={"width": 640, "height": 760})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        await pg.goto(f"http://127.0.0.1:{port}/render.html")
        await pg.wait_for_function("window.ready === true", timeout=60000)
        for key, color in COLORS.items():
            if ONLY and key not in ONLY:
                continue
            for tier in range(3):
                url = await pg.evaluate(f"window.renderOne({json.dumps(key)}, {tier}, {json.dumps(color)})")
                from PIL import Image
                im = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
                im.resize((384, 456), Image.LANCZOS).save(OUT / f"{key}_{tier}.png", optimize=True)
        print("errors:", errors[:5])
        await b.close()


asyncio.run(main())
