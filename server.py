#!/usr/bin/env python3
"""FashionDesigner local image generation gateway. Python standard library only.
Requires an explicitly configured OpenAI-compatible image endpoint.
Never stores or logs API keys. Serves the existing FashionDesigner UI locally.
"""
import base64
import json
import os
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from mesh_core import GeometryError, export_glb
import ipaddress

ROOT = Path(__file__).resolve().parent


def image_data_url(raw: bytes, b64: str) -> str:
    """Label the data URL with the image's real format (magic bytes), not a
    fixed png label: backends may return JPEG or WebP bytes."""
    if raw.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        mime = "image/webp"
    else:
        mime = "image/png"
    return f"data:{mime};base64," + b64
MAX_BODY = 64 * 1024

STATIC_FILES = {
    "/", "/index.html", "/generate.html", "/studio.html", "/3d-core.html",
    "/image-to-pattern.html", "/test-studio.html",
    "/docs/mesh-core.md", "/docs/integration.md",
}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        # The plain file server would otherwise hand out the whole tree,
        # including .git, the Python sources and the tests.
        if urlsplit(self.path).path not in STATIC_FILES:
            self.send_error(404)
            return
        super().do_GET()

    def do_HEAD(self):
        if urlsplit(self.path).path not in STATIC_FILES:
            self.send_error(404)
            return
        super().do_HEAD()

    def _content_length(self):
        """Content-Length as an int, or None when the header is not a number.

        int() on a bogus header used to raise outside every handler's error
        handling and drop the connection without any response.
        """
        try:
            return int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None

    def _same_site_json_request(self):
        """Only this server's own pages may call the POST APIs.

        The endpoint spends the configured image API, which may be billed,
        so any web page open in the browser must not be able to fire it.
        Browsers always send Origin on POST, and a cross-site form or
        "simple" fetch cannot claim Content-Type: application/json without
        a preflight this server never grants; requiring both stops them.
        """
        origin = self.headers.get("Origin")
        if origin and (urlsplit(origin).hostname or "") not in (
                "127.0.0.1", "localhost", "::1"):
            return False
        content_type = (self.headers.get("Content-Type") or "")
        return content_type.split(";")[0].strip().lower() == "application/json"

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/api/mesh":
            self.handle_mesh()
            return
        if path != "/api/generate":
            self.send_error(404)
            return
        length = self._content_length()
        if length is None:
            self.reply(400, {"error": "Content-Length must be an integer"})
            return
        if length <= 0 or length > MAX_BODY:
            self.reply(413, {"error": "Invalid request size"})
            return
        if not self._same_site_json_request():
            self.reply(403, {"error": "Forbidden: /api/generate accepts same-site JSON requests only"})
            return
        try:
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("request body must be a JSON object")
            prompt = data.get("prompt")
            if not isinstance(prompt, str) or not 1 <= len(prompt) <= 2000:
                raise ValueError("Prompt must be 1-2000 characters")
            endpoint = os.environ.get("FD_IMAGE_API_URL", "").strip()
            if not endpoint:
                raise ValueError("Configure FD_IMAGE_API_URL (localhost or HTTPS)")
            url = urlsplit(endpoint)
            host = url.hostname or ""
            if url.username or url.password or url.fragment or url.scheme not in ("http", "https"):
                raise ValueError("Invalid image API URL")
            try:
                ip = ipaddress.ip_address(host)
            except ValueError:
                ip = None
            if url.scheme == "http" and not (host == "localhost" or ip and ip.is_loopback):
                raise ValueError("HTTP backend must be loopback")
            if not host or (ip and not ip.is_loopback):
                raise ValueError("IP backends must be loopback")
            model = os.environ.get("FD_IMAGE_MODEL", "gpt-image-1")
            params = {
                "model": model,
                "prompt": "Single isolated clothing item, front view, centered, plain white background, no person, no mannequin. " + prompt,
                "size": "1024x1024",
            }
            if model.startswith("dall-e-"):
                params["response_format"] = "b64_json"
            payload = json.dumps(params).encode()
            headers = {"Content-Type": "application/json"}
            if os.environ.get("FD_IMAGE_API_KEY"):
                headers["Authorization"] = "Bearer " + os.environ["FD_IMAGE_API_KEY"]
            req = Request(endpoint, data=payload, headers=headers, method="POST")
            with urlopen(req, timeout=180) as response:
                if response.status != 200:
                    raise ValueError("Image backend failed")
                result = json.load(response)
            if not isinstance(result, dict):
                raise ValueError("Backend did not return a JSON object")
            entries = result.get("data")
            if not isinstance(entries, list) or not entries or not isinstance(entries[0], dict):
                raise ValueError("Backend did not return b64_json; check endpoint compatibility")
            image = entries[0].get("b64_json")
            if not image:
                raise ValueError("Backend did not return b64_json; check endpoint compatibility")
            raw = base64.b64decode(image, validate=True)
            if len(raw) > 15 * 1024 * 1024:
                raise ValueError("Image too large")
            self.reply(200, {"image": image_data_url(raw, image)})
        except (ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
            self.reply(400, {"error": str(e)})
        except (HTTPError, URLError, TimeoutError) as e:
            self.reply(502, {"error": "Image backend unavailable: " + str(e)})

    def handle_mesh(self):
        if not self._same_site_json_request():
            self.reply(403, {"error": "Forbidden: /api/mesh accepts same-site JSON requests only"})
            return
        length = self._content_length()
        if length is None:
            self.reply(400, {"error": "Content-Length must be an integer"})
            return
        if length <= 0 or length > 256 * 1024:
            self.reply(413, {"error": "Invalid mesh request size"})
            return
        try:
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("request body must be a JSON object")
            points = data.get("points")
            depth = data.get("depth")
            if not isinstance(points, list):
                raise ValueError("points must be an array")
            if not isinstance(depth, (int, float)) or isinstance(depth, bool):
                raise ValueError("depth must be a positive number")
            glb = export_glb(points, float(depth), input_unit=data.get("input_unit", "m"))
            self.send_response(200)
            self.send_header("Content-Type", "model/gltf-binary")
            self.send_header("Content-Length", str(len(glb)))
            self.send_header("Content-Disposition", 'attachment; filename="fashion-outline-extrusion.glb"')
            self.end_headers()
            self.wfile.write(glb)
        except (GeometryError, ValueError, TypeError, KeyError, OverflowError, json.JSONDecodeError) as e:
            self.reply(400, {"error": str(e)})
        except (BrokenPipeError, ConnectionResetError):
            return

    def reply(self, status, obj):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    print("FashionDesigner: http://127.0.0.1:8765/generate.html")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
