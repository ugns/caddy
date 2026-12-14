#!/usr/bin/env python3
"""Loopback-only OIDC acceptance tests against the actual built Caddy image."""
import base64
import contextlib
import hashlib
import http.client
import http.server
import json
import os
import pathlib
import secrets
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse
import uuid

IMAGE = os.environ.get("TEST_IMAGE", "localhost/caddy:ci")
CLIENT = "fixture-client"
DOMAIN = "internal.example"
COOKIE = "__Host-oidc-test"


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def openssl(*args, data=None):
    return subprocess.run(["openssl", *args], input=data, capture_output=True,
                          check=True, timeout=15).stdout


def podman(*args, check=True):
    return subprocess.run(["podman", *args], capture_output=True, text=True,
                          check=check, timeout=60)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def call(port, path="/", headers=None, method="GET", timeout=20, source=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout,
                                      source_address=(source, 0) if source else None)
    try:
        conn.request(method, path, headers=headers or {})
        resp = conn.getresponse()
        return resp.status, resp.headers, resp.read()
    finally:
        conn.close()


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        f = self.server
        if self.path == "/.well-known/openid-configuration":
            if f.discovery_unavailable:
                f.discovery_failures += 1
                self.reply(503, {})
                return
            self.reply(200, {
                "issuer": f.issuer, "authorization_endpoint": f.issuer + "/authorize",
                "token_endpoint": f.issuer + "/token", "jwks_uri": f.issuer + "/jwks",
                "userinfo_endpoint": f.issuer + "/userinfo",
                "id_token_signing_alg_values_supported": ["RS256"],
                "response_types_supported": ["code"],
                "subject_types_supported": ["public"],
                "token_endpoint_auth_methods_supported": ["client_secret_basic"],
            })
        elif self.path == "/jwks":
            if f.jwks_unavailable:
                f.jwks_failures += 1
                self.reply(503, {})
                return
            self.reply(200, {"keys": [f.jwk]})
        elif self.path == "/userinfo":
            if self.headers.get("Authorization") == "Bearer fixture-unavailable":
                f.userinfo_failures += 1
                self.reply(503, {})
            elif self.headers.get("Authorization") != "Bearer fixture-access":
                self.reply(401, {})
            else:
                # Deliberately differs from the ID-token hd claim.
                self.reply(200, {"sub": "fixture-user", "hd": DOMAIN})
        else:
            self.reply(404, {})

    def do_POST(self):
        f = self.server
        if self.path != "/token":
            self.reply(404, {})
            return
        values = urllib.parse.parse_qs(
            self.rfile.read(int(self.headers["Content-Length"])).decode())
        val = lambda key: values.get(key, [""])[0]
        auth = f.codes.pop(val("code"), None)
        f.exchanges += 1
        if (not auth or val("grant_type") != "authorization_code"
                or val("redirect_uri") != auth["redirect_uri"]
                or b64(hashlib.sha256(val("code_verifier").encode()).digest())
                != auth["challenge"] or auth["mode"] == "provider-error"):
            self.reply(400, {"error": "invalid_grant"})
            return
        mode = auth["mode"]
        now = int(time.time())
        claims = {"iss": f.issuer, "aud": CLIENT, "sub": "fixture-user",
                  "iat": now, "exp": now + 300, "hd": DOMAIN}
        if mode == "issuer":
            claims["iss"] += "/wrong"
        elif mode == "audience":
            claims["aud"] = "other-client"
        elif mode == "expired":
            claims["exp"] = now - 3600
        elif mode == "short":
            claims["exp"] = now + 4
        elif mode == "external":
            claims["hd"] = "external.example"
        elif mode == "missing":
            del claims["hd"]
        elif mode == "wrong-type":
            claims["hd"] = 123
        elif mode == "case":
            claims["hd"] = DOMAIN.upper()
        elif mode == "suffix":
            claims["hd"] = DOMAIN + ".invalid"
        elif mode == "prefix":
            claims["hd"] = "not-" + DOMAIN
        elif mode == "object":
            claims["hd"] = {"domain": DOMAIN}
        elif mode == "array-external":
            claims["hd"] = ["external.example"]
        elif mode == "missing-token":
            self.reply(200, {"access_token": "fixture-access", "token_type": "Bearer"})
            return
        token = f.sign(claims, mode == "signature")
        self.reply(200, {"access_token": ("fixture-unavailable" if mode == "userinfo-error"
                                          else "fixture-access"), "token_type": "Bearer",
                         "expires_in": 300, "id_token": token})


class Upstream(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.server.hits += 1
        self.server.last_cookie = self.headers.get("Cookie", "")
        self.send_response(200)
        self.send_header("X-Test-Upstream", "yes")
        self.end_headers()
        self.wfile.write(b"protected fixture")

    do_POST = do_GET


def start(stack, handler):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    stack.callback(server.server_close)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stack.callback(server.shutdown)
    return server


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def cookie(headers, name):
    for raw in headers.get_all("Set-Cookie", []):
        pair = raw.split(";", 1)[0]
        if pair.startswith(name + "="):
            return pair, raw
    raise AssertionError("expected cookie was not set: " + name)


def main():
    with contextlib.ExitStack() as stack:
        root = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
        signing_key = root / "signing.pem"
        wrong_signing_key = root / "wrong.pem"
        for path in (signing_key, wrong_signing_key):
            openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
                    "-out", str(path))
        modulus = openssl("rsa", "-in", str(signing_key), "-noout", "-modulus").decode().strip()
        provider = start(stack, Fixture)
        provider.issuer = "http://127.0.0.1:" + str(provider.server_port)
        provider.jwk = {"kty": "RSA", "kid": "fixture", "alg": "RS256", "use": "sig",
                        "n": b64(bytes.fromhex(modulus.split("=")[1])),
                        "e": b64(bytes.fromhex("010001"))}
        provider.codes = {}
        provider.exchanges = 0
        provider.userinfo_failures = 0
        provider.discovery_unavailable = False
        provider.discovery_failures = 0
        provider.jwks_unavailable = False
        provider.jwks_failures = 0

        def sign(claims, bad=False):
            header = b64(json.dumps({"alg": "RS256", "kid": "fixture"}).encode())
            payload = b64(json.dumps(claims).encode())
            data = (header + "." + payload).encode()
            signature = openssl("dgst", "-sha256", "-sign", str(wrong_signing_key if bad else signing_key),
                                data=data)
            return data.decode() + "." + b64(signature)

        provider.sign = sign
        upstream = start(stack, Upstream)
        upstream.hits = 0
        listen = port()
        origin = "http://127.0.0.1:" + str(listen)
        callback = origin + "/oauth2/callback"
        config = root / "Caddyfile"
        config.write_text(f"""{{
    admin off
    auto_https off
    oidc {{
        issuer {provider.issuer}
        client_id {CLIENT}
        client_secret {secrets.token_hex(16)}
        scope openid
        authenticate cookie {{
            name {COOKIE}
            secret {secrets.token_hex(32)}
            same_site lax
            id_claim hd
        }}
    }}
}}
{origin} {{
    bind 127.0.0.1
    route {{
        oidc {{
            allow {{
                user *
                claim hd {DOMAIN}
            }}
        }}
        reverse_proxy 127.0.0.1:{upstream.server_port}
    }}
}}
""")
        name = "caddy-oidc-test-" + uuid.uuid4().hex[:12]
        args = ("--network", "host", "-v", f"{config}:/test/Caddyfile:ro")
        podman("run", "--rm", *args, IMAGE, "caddy", "validate", "--config",
               "/test/Caddyfile", "--adapter", "caddyfile")
        baseline = config.read_text()
        invalid_configs = {
            "missing issuer": baseline.replace(f"        issuer {provider.issuer}\n", "", 1),
            "missing client ID": baseline.replace(f"        client_id {CLIENT}\n", "", 1),
            "invalid cookie secret": "\n".join(
                "            secret too-short" if line.startswith("            secret ")
                else line for line in baseline.split("\n")),
            "no allow rule": baseline.replace(
                f"            allow {{\n                user *\n"
                f"                claim hd {DOMAIN}\n            }}\n", "", 1),
        }
        invalid = root / "invalid.Caddyfile"
        for label, candidate in invalid_configs.items():
            require(candidate != baseline, "invalid configuration mutation failed: " + label)
            invalid.write_text(candidate)
            result = podman("run", "--rm", "--network", "host",
                            "-v", f"{invalid}:/test/Caddyfile:ro",
                            IMAGE, "caddy", "validate", "--config",
                            "/test/Caddyfile", "--adapter", "caddyfile", check=False)
            require(result.returncode == 1, "invalid configuration not rejected: " + label)
            print("PASS invalid configuration " + label, flush=True)

        def start_caddy():
            podman("run", "-d", "--name", name, *args, IMAGE, "caddy", "run",
                   "--config", "/test/Caddyfile", "--adapter", "caddyfile")
            deadline = time.monotonic() + 30
            while True:
                try:
                    with socket.create_connection(("127.0.0.1", listen), timeout=1):
                        return
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(.2)

        # Use a disposable cold instance: no cached successful discovery.
        provider.discovery_unavailable = True
        try:
            start_caddy()
            before = upstream.hits
            status, h, _ = call(listen, "/dashboard", {"Accept": "text/html"}, timeout=45)
            require(status >= 400 and status < 600, "discovery outage did not fail closed")
            require(not h.get("Location") and not h.get_all("Set-Cookie"),
                    "discovery outage initiated authentication")
            require(upstream.hits == before and not h.get("X-Test-Upstream"),
                    "discovery outage reached upstream")
            require(provider.discovery_failures == 6, "unexpected discovery retry count")
            print("PASS cold discovery HTTP 503 failure", flush=True)
        finally:
            podman("rm", "-f", name, check=False)
            provider.discovery_unavailable = False

        try:
            start_caddy()

            def denied(path="/", headers=None, method="GET"):
                before = upstream.hits
                status, h, body = call(listen, path, headers, method)
                require(status in (400, 401, 403, 404, 500, 502, 503), f"unexpected denial {status}")
                require(upstream.hits == before and not h.get("X-Test-Upstream"),
                        "denied request reached upstream")
                return status

            def begin(headers=None, path="/dashboard?view=1"):
                before = upstream.hits
                status, h, _ = call(listen, path, {"Accept": "text/html", **(headers or {})})
                require(status == 302 and upstream.hits == before, "login did not intercept")
                loc = urllib.parse.urlsplit(h["Location"])
                require(loc.scheme + "://" + loc.netloc == provider.issuer
                        and loc.path == "/authorize", "unexpected authorization origin")
                q = urllib.parse.parse_qs(loc.query)
                require(q["redirect_uri"] == [callback], "unexpected callback origin")
                require(q["code_challenge_method"] == ["S256"], "PKCE not S256")
                require(q["client_id"] == [CLIENT] and q["response_type"] == ["code"],
                        "unexpected OAuth parameters")
                require("no-store" in h.get("Cache-Control", ""), "cacheable login")
                state = q["state"][0]
                pair, raw = cookie(h, COOKIE + "|" + state)
                require("Secure" in raw and "HttpOnly" in raw and "SameSite=Lax" in raw,
                        "unsafe CSRF cookie")
                return state, pair, q["code_challenge"][0]

            def exchange(mode="valid", state_override=None, wrong_pkce=False, replay=False):
                state, csrf, challenge = begin()
                code = secrets.token_urlsafe(24)
                provider.codes[code] = {"mode": mode, "redirect_uri": callback,
                                        "challenge": "invalid" if wrong_pkce else challenge}
                path = "/oauth2/callback?" + urllib.parse.urlencode(
                    {"state": state_override or state, "code": code})
                before = upstream.hits
                failure_count = provider.userinfo_failures
                started = time.monotonic()
                # Five retries of immediate 503 responses take 31 seconds.
                # Keep the ordinary callback deadline unchanged.
                result = call(listen, path, {"Cookie": csrf},
                              timeout=45 if mode in ("userinfo-error", "jwks-error") else 20)
                if mode == "userinfo-error":
                    require(provider.userinfo_failures - failure_count == 6,
                            "unexpected UserInfo retry count")
                    require(time.monotonic() - started < 45,
                            "UserInfo failure exceeded fixture deadline")
                require(upstream.hits == before, "callback reached upstream")
                if replay:
                    require(result[0] == 302, "initial callback failed")
                    again = call(listen, path, {"Cookie": csrf})
                    require(again[0] == 400, "replayed authorization code accepted")
                    require(not any(x.startswith(COOKIE + "=") for x in
                                    again[1].get_all("Set-Cookie", [])),
                            "replayed callback issued session")
                    require(upstream.hits == before, "replayed callback reached upstream")
                return result

            denied()
            denied(method="POST")
            denied("/oauth2/callback?state=invalid&code=invalid")
            denied("/other/path")
            denied("/%2fother")
            token = sign({"iss": provider.issuer, "aud": CLIENT, "sub": "fixture-user",
                          "hd": DOMAIN, "exp": int(time.time()) + 300})
            denied(headers={"Authorization": "Bearer " + token})
            denied(headers={"X-Auth-Token": token})
            denied("/?access_token=" + token)
            print("PASS anonymous, alternate paths and non-cookie credentials", flush=True)

            begin({"X-Forwarded-Host": "untrusted.invalid",
                   "X-Forwarded-Proto": "https"})
            denied("//untrusted.invalid/path", {"Accept": "text/html"})
            print("PASS untrusted forwarded headers and unsafe return URI", flush=True)

            before = provider.exchanges
            require(exchange(state_override="wrong-state")[0] == 400, "state accepted")
            require(provider.exchanges == before, "invalid state reached token endpoint")
            require(exchange(wrong_pkce=True)[0] == 400, "PKCE mismatch accepted")
            print("PASS state and PKCE rejection", flush=True)
            # No successful token verification yet: exercise a cold JWKS outage.
            provider.jwks_unavailable = True
            try:
                status, h, _ = exchange("jwks-error")
                require(status == 400, "JWKS outage accepted a token")
                require(not any(x.startswith(COOKIE + "=") for x in
                                h.get_all("Set-Cookie", [])), "JWKS outage issued session")
                require(provider.jwks_failures == 6, "unexpected JWKS retry count")
                print("PASS cold JWKS HTTP 503 failure", flush=True)
            finally:
                provider.jwks_unavailable = False
            exchange(replay=True)
            print("PASS callback replay with consumed authorization code", flush=True)

            for mode in ("signature", "issuer", "audience", "expired", "missing-token",
                         "provider-error", "userinfo-error"):
                status, h, _ = exchange(mode)
                require(status == 400, "invalid token accepted: " + mode)
                require(not any(x.startswith(COOKIE + "=") for x in
                                h.get_all("Set-Cookie", [])), "invalid session issued")
                print("PASS rejected " + mode, flush=True)

            denied_claims = ("external", "missing", "wrong-type", "case", "suffix",
                             "prefix", "object", "array-external")
            for mode in (*denied_claims, "valid", "short"):
                status, h, _ = exchange(mode)
                require(status == 302 and "no-store" in h.get("Cache-Control", ""),
                        "callback failed: " + mode)
                require(h["Location"] == "/dashboard?view=1", "incorrect return path")
                session, raw = cookie(h, COOKIE)
                require("Secure" in raw and "HttpOnly" in raw and "SameSite=Lax" in raw
                        and "Domain=" not in raw, "unsafe session cookie")
                if mode in denied_claims:
                    denied(headers={"Cookie": session})
                else:
                    before = upstream.hits
                    status, h, body = call(listen, "/dashboard", {"Cookie": session})
                    require(status == 200 and h.get("X-Test-Upstream") == "yes"
                            and body == b"protected fixture" and upstream.hits == before + 1,
                            "valid session failed")
                    require(COOKIE not in upstream.last_cookie, "session leaked upstream")
                    if mode == "valid":
                        cookie_name, value = session.split("=", 1)
                        tampered = cookie_name + "=" + ("A" if value[0] != "A" else "B") + value[1:]
                        denied(headers={"Cookie": tampered})
                    else:
                        # Upstream v0.4.5 allows five seconds of clock skew
                        # beyond the ID-token expiry (session.ValidateClock).
                        # The fixture issues a four-second token; wait beyond
                        # both intervals, including a one-second margin.
                        time.sleep(10)
                        denied(headers={"Cookie": session})
                print("PASS session " + mode, flush=True)
        finally:
            podman("rm", "-f", name, check=False)

        # Distinct loopback source addresses model a trusted proxy and an
        # untrusted direct peer. No external network or DNS is involved.
        trusted_config = baseline.replace("    admin off\n",
            "    admin off\n    servers {\n"
            "        trusted_proxies static 127.0.0.2/32\n"
            "    }\n", 1)
        require(trusted_config != baseline, "trusted proxy configuration mutation failed")
        config.write_text(trusted_config)
        podman("run", "--rm", *args, IMAGE, "caddy", "validate", "--config",
               "/test/Caddyfile", "--adapter", "caddyfile")
        try:
            start_caddy()
            forwarded = {"Accept": "text/html", "X-Forwarded-Host": "portal.example",
                         "X-Forwarded-Proto": "https", "X-Forwarded-For": "192.0.2.20"}
            before = upstream.hits
            for source, expected in (("127.0.0.2", "https://portal.example/oauth2/callback"),
                                     ("127.0.0.1", callback)):
                status, h, _ = call(listen, "/dashboard", forwarded, source=source)
                require(status == 302, "proxy login did not redirect")
                loc = urllib.parse.urlsplit(h["Location"])
                require(loc.scheme + "://" + loc.netloc == provider.issuer,
                        "proxy login changed authorization provider")
                q = urllib.parse.parse_qs(loc.query)
                require(q["redirect_uri"] == [expected], "incorrect proxy callback origin")
                require("no-store" in h.get("Cache-Control", ""), "cacheable proxy login")
                require(upstream.hits == before, "proxy login reached upstream")
            print("PASS trusted and untrusted proxy callback origins", flush=True)
        finally:
            podman("rm", "-f", name, check=False)


if __name__ == "__main__":
    main()
