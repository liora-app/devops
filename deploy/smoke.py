"""Read-only acceptance checks against the production alias. Never follow OAuth or log cookies."""

import hashlib
import http.client
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import parse_qs, urlsplit

HOST = "liora-web-sigma.vercel.app"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def get(path, status=200):
    conn = http.client.HTTPSConnection(HOST, timeout=20)
    try:
        conn.request("GET", path, headers={"Cache-Control": "no-cache"})
        response = conn.getresponse()
        require(response.status == status, f"{path} returned {response.status}, expected {status}")
        return response.headers, response.read()
    finally:
        conn.close()


def verify(root):
    config = json.loads((root / "vercel.json").read_bytes())
    release = next(row["value"] for row in config["headers"][0]["headers"]
                   if row["key"].lower() == "x-liora-release")
    assets = set()
    for path, local in (("/", "index.html"), ("/chat/", "chat/index.html")):
        headers, data = get(path)
        require(headers.get("X-Liora-Release") == release, "Waiting for the new release alias")
        require(data == (root / "public" / local).read_bytes(), "Unexpected production HTML")
        require(headers.get("X-Frame-Options") == "DENY" and
                "frame-ancestors 'none'" in headers.get("Content-Security-Policy", "")
                and "max-age=31536000" in headers.get("Strict-Transport-Security", ""),
                "Missing web protections")
        if path == "/chat/":
            require("no-store" in headers.get("Cache-Control", ""), "Chat cache policy")
        references = re.findall(r'(?:src|href)="(/assets/[\w.-]+\.(?:js|css))"', data.decode())
        require(any(name.endswith(".js") for name in references), "Missing JS reference")
        assets.update(references)
    for asset in sorted(assets):
        _, data = get(asset)
        require(hashlib.sha256(data).digest() ==
                hashlib.sha256((root / "public" / asset[1:]).read_bytes()).digest(),
                "Unexpected production asset")
    headers, data = get("/api/v1/healthz")
    require(headers.get("X-Liora-Release") == release, "Wrong API release")
    require(json.loads(data) == {"status": "ok", "db": "ok"}, "Database readiness")
    require("no-store" in headers.get("Cache-Control", ""), "API cache policy")
    for endpoint in ("scenarios", "helplines"):
        require(bool(json.loads(get("/api/v1/" + endpoint)[1])), "Missing public API data")
    for endpoint, status in (("me", 401), ("consents", 401), ("auth/dev", 404), ("openapi.json", 404)):
        headers, _ = get("/api/v1/" + endpoint, status)
        require("no-store" in headers.get("Cache-Control", ""), "Private cache policy")
    headers, _ = get("/api/v1/auth/google/start?next=/chat/", 302)
    url = urlsplit(headers.get("Location", ""))
    params = parse_qs(url.query)
    require(url.scheme == "https" and url.hostname == "accounts.google.com", "Google sign-in")
    require(params.get("redirect_uri") == [f"https://{HOST}/api/v1/auth/google/callback"],
            "OAuth callback")
    require(params.get("code_challenge_method") == ["S256"] and params.get("code_challenge")
            and params.get("state"), "PKCE and state")
    cookie = headers.get("Set-Cookie", "").lower()
    require(all(key in cookie for key in ("httponly", "secure", "samesite=lax",
                                          "path=/api/v1/auth/google")), "OAuth cookie")
    print(f"Verified release {release} on {HOST}: both pages, {len(assets)} assets, DB, API and OAuth")


if __name__ == "__main__":
    for attempt in range(6):
        try:
            verify(Path(sys.argv[1]))
            break
        except (ValueError, OSError, http.client.HTTPException) as exc:
            if attempt == 5:
                # Never include untrusted upstream content in a public workflow log.
                message = str(exc) if type(exc) is ValueError else type(exc).__name__
                raise SystemExit("Production check failed: " + message) from None
            time.sleep(5)
