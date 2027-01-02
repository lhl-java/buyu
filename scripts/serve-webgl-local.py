"""
Lightweight threaded HTTP server for local WebGL testing of 灵海仙渔 (buyu):
  - Serves dist/webgl/ at /
  - Maps /StreamingAssets/BuyuArt/* to the matching dist/cdn-<theme>/BuyuArt catalog
  - Adds CORS + WASM/JS/GZ/BR headers so Unity WebGL2 boots smoothly on http://127.0.0.1:<port>/
"""
import argparse
import functools
import mimetypes
import re
import os
import posixpath
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
WEBGL_DIR = ROOT / "dist" / "webgl"
CDN_ART_DIR = ROOT / "dist" / "cdn" / "BuyuArt"

mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/octet-stream", ".data")


class BuyuWebGLHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        self.send_header("Cache-Control", "no-cache")
        path = self.path.split("?", 1)[0]
        if path.endswith(".bin"):
            self.send_header("Vary", "Accept-Encoding")
            if getattr(self, "_brotli_block", False):
                self.send_header("Content-Encoding", "br")
        elif path.endswith(".gz"):
            self.send_header("Content-Encoding", "gzip")
        elif path.endswith(".br"):
            self.send_header("Content-Encoding", "br")
        super().end_headers()

    def guess_type(self, path):
        if path.endswith(".bin.br"):
            return "application/octet-stream"
        if path.endswith(".wasm.gz") or path.endswith(".wasm.br") or path.endswith(".wasm"):
            return "application/wasm"
        if path.endswith(".js.gz") or path.endswith(".js.br"):
            return "application/javascript"
        if path.endswith(".data.gz") or path.endswith(".data.br") or path.endswith(".data"):
            return "application/octet-stream"
        return super().guess_type(path)

    def translate_path(self, path):
        clean = unquote(path.split("?", 1)[0].split("#", 1)[0])
        prefix = "/StreamingAssets/BuyuArt/"
        if clean.startswith(prefix):
            rel = posixpath.normpath(clean[len(prefix):]).lstrip("/")
            candidate = (CDN_ART_DIR / rel.replace("/", os.sep)).resolve()
            if candidate.is_relative_to(CDN_ART_DIR.resolve()) and candidate.is_file():
                self._brotli_block = False
                if clean.endswith(".bin") and re.search(
                        r"(?:^|,)\s*br\s*(?:;\s*q=(?:1(?:\.0+)?|0\.\d*[1-9]\d*)\s*)?(?:,|$)",
                        self.headers.get("Accept-Encoding", ""), re.I):
                    compressed = candidate.with_suffix(".bin.br").resolve()
                    if compressed.is_relative_to(CDN_ART_DIR.resolve()) and compressed.is_file():
                        self._brotli_block = True
                        return str(compressed)
                return str(candidate)
            return str(CDN_ART_DIR / ".missing")
        return super().translate_path(path)

    def log_message(self, format, *args):
        # Keep daemon stdout concise (skip noisy 200 asset ticks, log non-200 or index)
        if len(args) >= 2 and str(args[1]) == "200" and "/assets/" in str(args[0]):
            return
        super().log_message(format, *args)


def main():
    global WEBGL_DIR, CDN_ART_DIR
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("--theme", choices=("dao_q", "coc_cartoon", "native", "all"))
    parser.add_argument("--on-demand", action="store_true", help="Serve the locally verified split player")
    args = parser.parse_args()

    if args.on_demand:
        if args.theme not in (None, "dao_q"):
            parser.error("The split build currently targets dao_q")
        WEBGL_DIR = ROOT / "dist/webgl-split-dao_q"
        CDN_ART_DIR = ROOT / "dist/cdn-split-dao_q/BuyuArt"
    elif args.theme and args.theme != "all":
        WEBGL_DIR = ROOT / "dist" / f"webgl-{args.theme}"
        CDN_ART_DIR = ROOT / "dist" / f"cdn-{args.theme}" / "BuyuArt"
    elif not args.theme and not WEBGL_DIR.is_dir() and (ROOT / "dist" / "webgl-dao_q").is_dir():
        WEBGL_DIR = ROOT / "dist" / "webgl-dao_q"
        CDN_ART_DIR = ROOT / "dist" / "cdn-dao_q" / "BuyuArt"

    if not (WEBGL_DIR / "index.html").is_file():
        raise SystemExit(f"Missing WebGL build directory: {WEBGL_DIR}")
    if not CDN_ART_DIR.is_dir():
        raise SystemExit(f"Missing exported CDN art directory: {CDN_ART_DIR}")

    handler = functools.partial(BuyuWebGLHandler, directory=str(WEBGL_DIR))
    httpd = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"[Buyu WebGL] Serving {WEBGL_DIR} (+ /StreamingAssets/BuyuArt -> {CDN_ART_DIR}) at http://{args.host}:{args.port}/", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
