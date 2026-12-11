#!/usr/bin/env python3
"""Exercise the built image using loopback-only, host-network test fixtures."""
import contextlib
import http.server
import json
import os
import pathlib
import socket
import socketserver
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid

IMAGE = os.environ.get("TEST_IMAGE", "localhost/caddy:ci")
PAYLOAD = bytes(range(256)) * 4
SIGNATURE = b"\r\n\r\n\x00\r\nQUIT\n"


def podman(*args, check=True):
    return subprocess.run(["podman", *args], check=check, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)


def exact(sock, size):
    result = bytearray()
    while len(result) < size:
        part = sock.recv(size - len(result))
        if not part:
            raise EOFError("unexpected EOF")
        result.extend(part)
    return bytes(result)


class HTTP(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        data = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Test-Upstream", "yes")
        self.end_headers()
        self.wfile.write(data)


class TCP(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        if self.server.proxy:
            header = exact(self.request, 16)
            assert header[:12] == SIGNATURE, header
            assert header[12:14] == b"\x21\x11", header
            length = struct.unpack("!H", header[14:])[0]
            assert length >= 12
            address = exact(self.request, length)
            source = socket.inet_ntoa(address[:4])
            destination = socket.inet_ntoa(address[4:8])
            sport, dport = struct.unpack("!HH", address[8:12])
            self.request.sendall(struct.pack("!4s4sHH", socket.inet_aton(source),
                                            socket.inet_aton(destination), sport, dport))
        data = exact(self.request, len(PAYLOAD))
        self.request.sendall(data[::-1])


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True


def start_fixture(stack, cls, proxy=False):
    server = Server(("127.0.0.1", 0), cls)
    server.proxy = proxy
    stack.callback(server.server_close)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stack.callback(server.shutdown)
    return server.server_address[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for(fn):
    deadline = time.monotonic() + 30
    while True:
        try:
            return fn()
        except (OSError, subprocess.CalledProcessError) as err:
            if time.monotonic() >= deadline:
                raise RuntimeError("readiness timeout") from err
            time.sleep(0.25)


def request(port, data):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/", data=data)
    with urllib.request.urlopen(req, timeout=3) as response:
        return response.read(), response.headers.get("X-Test-Upstream")


def main():
    name = "caddy-test-" + uuid.uuid4().hex[:12]
    with contextlib.ExitStack() as stack:
        root = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
        http_backend = start_fixture(stack, HTTP)
        tcp_backend = start_fixture(stack, TCP)
        proxy_backend = start_fixture(stack, TCP, proxy=True)
        http_port, tcp_port, tls_port, admin_port = [port() for _ in range(4)]
        assert len({http_port, tcp_port, tls_port, admin_port}) == 4
        for directory in ("data", "config"):
            (root / directory).mkdir()
        # Caddy's own internal CA exercises certificate storage without ACME or external DNS.
        caddyfile = root / "Caddyfile"
        caddyfile.write_text(f"""{{
    admin 127.0.0.1:{admin_port}
    skip_install_trust
    auto_https disable_redirects
}}
http://127.0.0.1:{http_port} {{
    reverse_proxy 127.0.0.1:{http_backend}
}}
""")
        mounts = ["-v", f"{root}:/test:ro", "-v", f"{root}/data:/data",
                  "-v", f"{root}/config:/config"]
        def run(*args):
            return podman("run", "--rm", "--network", "host", *mounts, IMAGE, *args)

        config = json.loads(run("caddy", "adapt", "--config", "/test/Caddyfile",
                                "--adapter", "caddyfile").stdout)
        def route(backend, protocol=False):
            handler = {"handler": "proxy", "upstreams": [{"dial": [f"127.0.0.1:{backend}"]}]}
            if protocol:
                handler["proxy_protocol"] = "v2"
            return handler
        config["apps"]["tls"] = {"automation": {"policies": [
            {"subjects": ["localhost"], "issuers": [{"module": "internal"}]}]},
            "certificates": {"automate": ["localhost"]}}
        config["apps"]["layer4"] = {"servers": {
            "tcp": {"listen": [f"127.0.0.1:{tcp_port}"], "routes": [
                {"handle": [route(tcp_backend)]}]},
            "tls": {"listen": [f"127.0.0.1:{tls_port}"], "routes": [
                {"handle": [{"handler": "tls", "connection_policies": [{}]},
                            route(proxy_backend, True)]}]}}}
        config_path = root / "config.json"
        config_path.write_text(json.dumps(config))
        invalid = root / "invalid.json"
        invalid.write_text(json.dumps({"apps": {"layer4": {"servers": {"bad": {
            "listen": [":12345"], "routes": [{"handle": [{"handler": "not_a_real_handler"}]}]}}}}}))
        result = podman("run", "--rm", "--network", "host", *mounts, IMAGE,
                        "caddy", "validate", "--config", "/test/invalid.json", check=False)
        assert result.returncode != 0 and "not_a_real_handler" in result.stderr, result.stderr
        run("caddy", "validate", "--config", "/test/config.json")
        try:
            podman("run", "-d", "--name", name, "--network", "host", *mounts, IMAGE,
                   "caddy", "run", "--config", "/test/config.json")
            assert wait_for(lambda: request(http_port, PAYLOAD)) == (PAYLOAD, "yes")
            print("PASS HTTP reverse proxy", flush=True)
            with socket.create_connection(("127.0.0.1", tcp_port), timeout=5) as sock:
                sock.sendall(PAYLOAD)
                assert exact(sock, len(PAYLOAD)) == PAYLOAD[::-1]
            print("PASS TCP proxy", flush=True)
            ca = root / "data/caddy/pki/authorities/local/root.crt"
            def tls_exchange():
                ctx = ssl.create_default_context(cafile=str(ca))
                with socket.create_connection(("127.0.0.1", tls_port), timeout=5,
                                              source_address=("127.0.0.2", 0)) as raw:
                    source = raw.getsockname()
                    with ctx.wrap_socket(raw, server_hostname="localhost") as sock:
                        sock.sendall(PAYLOAD)
                        header = exact(sock, 12)
                        src, dst, sport, dport = struct.unpack("!4s4sHH", header)
                        assert (socket.inet_ntoa(src), sport) == source
                        assert (socket.inet_ntoa(dst), dport) == ("127.0.0.1", tls_port)
                        assert exact(sock, len(PAYLOAD)) == PAYLOAD[::-1]
            wait_for(tls_exchange)
            print("PASS trusted TLS termination and PROXY v2", flush=True)
            ca_before = ca.read_bytes()
            before = podman("inspect", "--format", "{{.State.Pid}}", name).stdout
            # Change HTTP routing, leave Layer 4 active.
            config["apps"]["http"]["servers"] = {"reload": {
                "listen": [f"127.0.0.1:{http_port}"], "routes": [
                    {"handle": [{"handler": "static_response", "body": "reloaded"}]}]}}
            config_path.write_text(json.dumps(config))
            podman("exec", name, "caddy", "reload", "--config", "/test/config.json",
                   "--address", f"127.0.0.1:{admin_port}")
            assert request(http_port, b"") == (b"reloaded", None)
            assert podman("inspect", "--format", "{{.State.Pid}}", name).stdout == before
            tls_exchange()
            print("PASS reload without process restart", flush=True)
            assert (root / "config/caddy/autosave.json").is_file()
            podman("stop", "--time", "10", name)
            assert podman("inspect", "--format", "{{.State.ExitCode}}", name).stdout.strip() == "0"
            podman("rm", name)
            podman("run", "-d", "--name", name, "--network", "host", *mounts, IMAGE,
                   "caddy", "run", "--resume")
            assert wait_for(lambda: request(http_port, b"")) == (b"reloaded", None)
            wait_for(tls_exchange)
            assert ca.read_bytes() == ca_before
            print("PASS persistent data/config and resume", flush=True)
            podman("stop", "--time", "10", name)
            assert podman("inspect", "--format", "{{.State.ExitCode}}", name).stdout.strip() == "0"
            print("PASS graceful shutdown", flush=True)
        finally:
            logs = podman("logs", name, check=False)
            print(logs.stdout, logs.stderr, flush=True)
            podman("rm", "-f", name, check=False)


if __name__ == "__main__":
    main()
