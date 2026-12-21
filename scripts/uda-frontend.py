#!/usr/bin/env python3
"""Build or activate the Notes frontend for the checkout's exact Git revision."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen


def verify(output):
    manifest = json.loads((output / "manifest.json").read_text())
    entry = manifest["src/main.tsx"]
    if not entry.get("isEntry") or not entry.get("css"):
        raise ValueError("Notes Vite entry point or CSS is missing")
    assets = set()
    for chunk in manifest.values():
        assets.update([chunk["file"], *chunk.get("css", []), *chunk.get("assets", [])])
        for dependency in chunk.get("imports", []) + chunk.get("dynamicImports", []):
            if dependency not in manifest:
                raise ValueError(f"Missing Vite import: {dependency}")
    for relative in assets:
        asset = output / relative
        if (not asset.resolve().is_relative_to(output.resolve())
                or not asset.is_file() or not asset.stat().st_size):
            raise ValueError(f"Invalid Vite asset: {relative}")
    print(f"Verified Notes manifest and {len(assets)} assets", flush=True)
    return entry, assets


def build(repo, revision, release, node_bin):
    env = dict(os.environ, PATH=f"{node_bin}:{os.environ['PATH']}")
    node = subprocess.check_output(["node", "--version"], env=env, text=True).strip()
    if int(node[1:].split(".")[0]) < 22:
        raise ValueError(f"Notes needs Node.js 22 or later, found {node}")
    with tempfile.TemporaryDirectory(prefix=".build-", dir=release.parent) as tmp:
        checkout = Path(tmp)
        archive = checkout / "source.tar"
        subprocess.run(["git", "-C", repo, "archive", "-o", archive, revision], check=True)
        subprocess.run(["tar", "-xf", archive, "-C", checkout], check=True)
        for command in (["npm", "ci", "--no-audit", "--no-fund"], ["npm", "run", "build"]):
            subprocess.run(command, cwd=checkout / "frontend", env=env, check=True)
        output = checkout / "static/v3"
        verify(output)
        output.rename(release)
    print(f"Built Notes frontend for {revision} using Node {node}", flush=True)


def check_service(port, release, entry, assets):
    base = f"http://127.0.0.1:{port}"

    def get(path):
        with urlopen(base + path, timeout=4) as response:
            return response.read()

    deadline = time.monotonic() + 25
    while True:
        try:
            health = json.loads(get("/api/health"))
            if health.get("status") != "ok":
                raise RuntimeError("Notes API health check failed")
            break
        except (URLError, TimeoutError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)

    if not get("/"):
        raise RuntimeError("Empty Notes v2 page")
    workspace = get("/v3")
    for relative in [entry["file"], *entry["css"]]:
        if f"/static/v3/{relative}".encode() not in workspace:
            raise RuntimeError(f"Notes v3 did not serve the release entry: {relative}")
    for relative in sorted(assets):
        if get(f"/static/v3/{relative}") != (release / relative).read_bytes():
            raise RuntimeError(f"Notes served unexpected frontend asset: {relative}")
    print("Notes API, v2, v3 and frontend asset checks passed", flush=True)


def restart(repo, release, unit, port):
    entry, assets = verify(release)
    live = repo / "static/v3"
    if live.exists() and not live.is_symlink():
        raise ValueError("Move the existing static/v3 directory aside before adopting the UDA hook")
    with tempfile.TemporaryDirectory(prefix=".v3-switch-", dir=live.parent) as tmp:
        link = Path(tmp) / "v3"
        link.symlink_to(release, target_is_directory=True)
        link.replace(live)
    subprocess.run(["systemctl", "--user", "restart", unit], check=True)
    check_service(port, release, entry, assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "restart", "verify"])
    parser.add_argument("--repo", type=Path, default=Path.home() / "flask/Notes")
    parser.add_argument("--cache", type=Path, default=Path.home() / ".local/state/deployment-agent/notes-frontend")
    parser.add_argument("--node-bin", type=Path, default=Path("/usr/bin"))
    parser.add_argument("--unit", default="migrated-flask@Notes.service")
    parser.add_argument("--port", type=int, default=5063)
    parser.add_argument("--output", type=Path, default=Path("static/v3"))
    args = parser.parse_args()
    if args.action == "verify":
        verify(args.output)
        return
    repo = args.repo.resolve()
    revision = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    release = cache / revision
    if args.action == "build":
        if release.exists():
            verify(release)
        else:
            build(repo, revision, release, args.node_bin)
    else:
        restart(repo, release, args.unit, args.port)


if __name__ == "__main__":
    main()
