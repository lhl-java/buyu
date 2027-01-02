"""Invoked by the Go fixture via check_webgl_local.py --proxy <executable>."""
import base64
import http.client
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import time

from build_city_packs import ROOT, THEMES


def check(port, cert, web, art):
    context = ssl.create_default_context(cafile=str(cert))

    def request(path, *, body=None, headers=None, status=200):
        conn = http.client.HTTPSConnection("127.0.0.1", port, timeout=20, context=context)
        try:
            conn.request("POST" if body else "GET", path, json.dumps(body) if body else None,
                         headers or {"Accept-Encoding": "br, gzip"})
            response = conn.getresponse()
            if response.status != status:
                raise ValueError(f"{path}: HTTP {response.status}, expected {status}")
            return response.headers, response.read() if status != 101 else b""
        finally:
            conn.close()

    if request("/", headers={"Accept-Encoding": "identity"})[1] != (web / "index.html").read_bytes():
        raise ValueError("wrong WebGL index")
    for ext, mime in (("wasm", "application/wasm"), ("data", "application/octet-stream"),
                      ("js", "application/javascript")):
        file = next((web / "Build").glob("*." + ext + ".br"))
        headers, raw = request("/Build/" + file.name)
        if (headers.get_content_type() != mime or headers.get("Content-Encoding") != "br"
                or raw != file.read_bytes() or "no-cache" not in headers.get("Cache-Control", "")):
            raise ValueError(f"{file.name}: {headers}")
    request("/Build/missing.wasm.br", status=404)
    block = next((art / "blocks").glob("*.bin"))
    for prefix in ("/BuyuArt/", "/StreamingAssets/BuyuArt/"):
        for name in ("theme_catalog.json", "city_pack_catalog.json", "blocks/" + block.name):
            headers, raw = request(prefix + name, headers={"Accept-Encoding": "identity"})
            expected = "immutable" if name.endswith(".bin") else "no-cache"
            if (expected not in headers.get("Cache-Control", "") or raw != (art / name).read_bytes()
                    or headers.get("Access-Control-Allow-Origin") != "*"):
                raise ValueError(f"{prefix + name}: {headers}")
        for sidecar in (art / "blocks").glob("*.bin.br"):
            name = prefix + "blocks/" + sidecar.stem
            for accept, compressed in [("gzip, br", True), ("br;q=0, identity", False)]:
                headers, raw = request(name, headers={"Accept-Encoding": accept})
                expected = sidecar if compressed else sidecar.with_suffix("")
                if (raw != expected.read_bytes() or headers.get("Content-Encoding") != ("br" if compressed else None)
                        or "accept-encoding" not in headers.get("Vary", "").lower()
                        or "immutable" not in headers.get("Cache-Control", "")):
                    raise ValueError(f"Unexpected variant for {name}, {accept}: {headers}")
        request(prefix + "blocks/missing.bin", status=404)
        for module in (art / "runtime").glob("*.wasm.br"):
            headers, raw = request(prefix + "runtime/" + module.name)
            if (headers.get_content_type() != "application/wasm" or headers.get("Content-Encoding") != "br"
                    or headers.get("Access-Control-Allow-Origin") != "*"
                    or "immutable" not in headers.get("Cache-Control", "") or raw != module.read_bytes()):
                raise ValueError(f"Invalid {prefix}runtime/{module.name} response: {headers}")
        request(prefix + "runtime/missing.wasm.br", status=404)
    request("/healthz", headers={"Accept-Encoding": "identity"})
    post = {"Content-Type": "application/json"}
    login = json.loads(request("/api/player/login", body={"player_id": 24310, "display_name": "仙港"}, headers=post)[1])
    post["Authorization"] = "Bearer " + login["session_token"]
    reply = json.loads(request("/api/fishing/join-sea", body={"player_id": 24310, "sea_zone": 1}, headers=post)[1])
    if (reply.get("battle_host"), reply.get("battle_ws_port"), reply.get("battle_ws_tls")) != ("127.0.0.1", port, True):
        raise ValueError("wrong advertised WSS endpoint")
    request("/ws", headers={"Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Version": "13",
                             "Sec-WebSocket-Key": base64.b64encode(os.urandom(16)).decode()}, status=101)
    print("HTTPS index, 3 Brotli payloads, cache policy, 2 CDN routes, 404, login, join and WSS 101 passed")


def run(binary, api, ws, public):
    theme = os.environ["BUYU_TEST_THEME"]
    if (theme not in THEMES and theme not in {"split-" + k for k in THEMES}) or not api.startswith("127.0.0.1:") or not ws.isdigit():
        raise ValueError("expected local fixture")
    port = int(public)
    web, cdn = (ROOT / "dist" / (name + theme) for name in ("webgl-", "cdn-"))
    nginx = binary.stem.lower() == "nginx"
    template = "nginx/buyu.conf" if nginx else "caddy/Caddyfile"
    source = (ROOT / "deploy" / template).read_text("utf8")
    source = source.replace("127.0.0.1:8081", api).replace("127.0.0.1:19101", "127.0.0.1:" + ws)
    source = source.replace("/var/www/buyu/webgl", web.as_posix()).replace("/var/www/buyu/cdn", cdn.as_posix())
    hidden = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as directory:
        work = Path(directory)
        (work / "logs").mkdir()
        cert = work / "tls.crt"
        openssl = os.environ.get("OPENSSL_EXE") or shutil.which("openssl") or "openssl"
        subprocess.run([openssl, "req", "-newkey", "rsa:2048", "-nodes", "-x509", "-days", "1",
                        "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-out", cert.name, "-keyout", "tls.key"], cwd=work, creationflags=hidden,
                       check=True, stderr=subprocess.PIPE, timeout=45)
        if nginx:
            (work / "temp").mkdir()
            mime = next(p for p in (binary.parent / "conf/mime.types", Path("/etc/nginx/mime.types")) if p.is_file())
            shutil.copyfile(mime, work / "mime.types")
            source = source[:source.index("server {\n    listen 80;")] + source[source.index("server {\n    listen 443 "):]
            source = source.replace("listen 443 ssl;", f"listen 127.0.0.1:{port} ssl;")
            source = source.replace("/etc/letsencrypt/live/buyu.example.com/fullchain.pem", "tls.crt")
            source = source.replace("/etc/letsencrypt/live/buyu.example.com/privkey.pem", "tls.key")
            conf = "daemon off; master_process off; events {} http { include mime.types;\n" + source + "\n}"
            (work / "nginx.conf").write_text(conf, "utf8")
            args = ["nginx", "-p", work.as_posix() + "/", "-c", "nginx.conf"]
        else:
            conf = source.replace("buyu.example.com {", "{\n admin off\n auto_https off\n persist_config off\n}\n"
                                  f"https://127.0.0.1:{port} {{\n bind 127.0.0.1\n tls tls.crt tls.key")
            (work / "Caddyfile").write_text(conf, "utf8")
            args = ["caddy", "run", "--config", "Caddyfile", "--adapter", "caddyfile"]
        if "127.0.0.1:" + str(port) not in conf or "listen 80;" in conf:
            raise ValueError("proxy fixture must run on loopback")
        with (work / "run.log").open("wb") as log:
            proc = subprocess.Popen(args, executable=str(binary), cwd=work, stdout=log, stderr=log,
                                    env=dict(os.environ, APPDATA=directory, XDG_DATA_HOME=directory,
                                             XDG_CONFIG_HOME=directory), creationflags=hidden)
            try:
                for _ in range(120):
                    if proc.poll() is not None:
                        raise RuntimeError((work / "run.log").read_text("utf8", errors="replace")[-1000:])
                    try:
                        check(port, cert, web, cdn / "BuyuArt")
                        return
                    except ConnectionRefusedError:
                        time.sleep(0.2)
                raise TimeoutError("proxy did not listen")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=15)


if __name__ == "__main__":
    run(Path(sys.argv[1]), *sys.argv[2:])
