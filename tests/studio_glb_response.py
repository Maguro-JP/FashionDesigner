"""Browser regression for stale responses from Studio's GLB export."""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue

from playwright.sync_api import expect, sync_playwright


SHAPE = b'{"schema":"fashiondesigner.shape.v2","points":[[0,0],[30,0],[30,15],[0,15]]}'
BODY = b"mock mesh bytes; this test checks browser delivery, not GLB geometry"
ABORT = "古いGLBは保存しませんでした"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("studio", type=Path)
    parser.add_argument("--expect-bug", action="store_true")
    args = parser.parse_args()
    html = args.studio.read_bytes()
    calls = Queue()
    plans = Queue()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html)

        def do_POST(self):
            assert self.path == "/api/mesh"
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            code, gate = plans.get(timeout=8)
            data = BODY if code == 200 else b'{"error":"old request failed"}'
            self.send_response(code)
            self.send_header("Content-Type", "model/gltf-binary" if code == 200 else "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.flush()
            calls.put(payload)
            if gate.wait(8):
                self.wfile.write(data)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, sync_playwright() as p:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        browser = p.chromium.launch()
        try:
            for code, modified in ((200, True), (503, True), (200, False), (503, False)):
                page = browser.new_page(accept_downloads=True)
                downloads = []
                page.on("download", lambda download: downloads.append(download))
                page.goto(f"http://127.0.0.1:{server.server_port}/studio.html")
                page.locator("#import").set_input_files(dict(
                    name="shape.json", mimeType="application/json", buffer=SHAPE))
                expect(page.locator("#status")).to_contain_text("形状JSONを読み込みました")
                gate = threading.Event()
                plans.put((code, gate))
                button, status = page.locator("#glb"), page.locator("#status")
                page.locator("#depthmm").fill("10")
                button.click()
                try:
                    payload = calls.get(timeout=5)
                    assert payload["depth"] == 10 and len(payload["points"]) == 4
                    expect(button).to_be_disabled()
                    if modified:
                        page.locator("#depthmm").fill("25")
                finally:
                    gate.set()
                if modified and not args.expect_bug:
                    expect(status).to_contain_text(ABORT)
                elif code == 200:
                    expect(status).to_contain_text("GLBを書き出しました")
                else:
                    expect(status).to_contain_text("old request failed")
                expect(button).to_be_enabled()
                # A click on the temporary link precedes status publication. Flush
                # pending browser event delivery before checking for downloads.
                page.wait_for_timeout(150)
                expected = code == 200 and (args.expect_bug or not modified)
                assert len(downloads) == int(expected), (code, modified, len(downloads))
                if expected:
                    assert downloads[0].suggested_filename == "fashion-outline-extrusion.glb"
                    assert downloads[0].path().read_bytes() == BODY
                page.close()
                print("verified", code, "changed" if modified else "unchanged",
                      "download" if expected else "no download", flush=True)
        finally:
            browser.close()
            server.shutdown()
            thread.join(timeout=2)


if __name__ == "__main__":
    main()
