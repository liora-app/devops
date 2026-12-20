"""Build a minimal Vercel source tree. No secrets or Git metadata belong in this tree."""

import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

CONFIG = Path(__file__).with_name("vercel.json")
STATIC = {".bin", ".css", ".gif", ".glb", ".gltf", ".html", ".ico", ".jpeg", ".jpg",
          ".js", ".json", ".md", ".png", ".svg", ".txt", ".webmanifest", ".webp",
          ".woff", ".woff2", ".avif", ".wasm", ".xml", ".mp3", ".ogg", ".mp4", ".webm"}


def safe_file(root, path):
    relative = path.relative_to(root)
    if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file():
        raise ValueError("Expected a regular file within the source directory")
    if any(part.startswith(".") for part in relative.parts):
        raise ValueError("Hidden files are not release assets")
    return relative


def build(server, web, out):
    server, web, out = (Path(p).resolve() for p in (server, web, out))
    if out.exists() or any(out.is_relative_to(root) for root in (server, web)):
        raise ValueError("Use a fresh output directory outside both inputs")
    for name in ("index.html", "chat/index.html"):
        html = (web / name).read_text(encoding="utf8")
        if "Cloudflare Workers AI" not in html or "duckdns.org" in html or "Ollama Cloud" in html:
            raise ValueError("Review the production origin and AI disclosure")
    if (server / ".python-version").read_text().strip() != "3.13":
        raise ValueError("Review the Python version before changing the runtime")
    files = {}
    for src in web.rglob("*"):
        if src.is_symlink():
            raise ValueError("Static links are forbidden")
        if src.is_dir():
            continue
        key = safe_file(web, src)
        if src.suffix.lower() not in STATIC or key.parts[0] in {"api", "app", "node_modules"}:
            raise ValueError("Unexpected static file type or path")
        files["public/" + key.as_posix()] = src.read_bytes()
    for name in ("api/index.py", "app/main.py", "app/distributed.py", "app/safety/helplines.json"):
        if not (server / name).is_file():
            raise ValueError("Missing API entrypoint, runtime module or data")
    for src in [server / "api/index.py", server / "app/safety/helplines.json",
                *(server / "app").rglob("*.py")]:
        name = safe_file(server, src).as_posix()
        data = src.read_bytes()
        if src.suffix == ".py":
            ast.parse(data)
        else:
            json.loads(data)
        files[name] = data
    files[".python-version"] = b"3.13\n"
    # Only locked PyPI wheels/sdists. No arbitrary local, VCS or URL requirements.
    exported = subprocess.check_output(
        ["uv", "export", "--project", str(server), "--locked", "--no-dev", "--no-emit-project",
         "--no-header", "--no-annotate", "--no-hashes", "--format", "requirements-txt"],
        text=True, encoding="utf8",
    )
    deps = []
    for line in exported.splitlines():
        if not re.fullmatch(r"[\w.-]+==[\w.+!-]+(?: ; [\w.'\" ()=<>!,*-]+)?", line):
            raise ValueError("Only pinned runtime dependencies are accepted")
        if not line.startswith(("alembic==", "mako==", "markupsafe==")):
            deps.append(line)
    if not all(any(dep.startswith(name + "==") for dep in deps)
               for name in ("asyncpg", "certifi", "fastapi", "openai")):
        raise ValueError("Incomplete runtime dependencies")
    files["requirements.txt"] = ("\n".join(deps) + "\n").encode()
    config = json.loads(CONFIG.read_bytes())
    digest = hashlib.sha256(CONFIG.read_bytes())
    for name, data in sorted(files.items()):
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    release = digest.hexdigest()[:20]
    config["headers"][0]["headers"].append({"key": "X-Liora-Release", "value": release})
    files["vercel.json"] = (json.dumps(config, indent=2) + "\n").encode()
    out.mkdir(parents=True)
    for name, data in files.items():
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"Release {release} assembled from {len(files)} files")
    return release


if __name__ == "__main__":
    build(*sys.argv[1:])
