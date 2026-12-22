"""Trusted bootstrap sent to the approved Python image, never run by Flask."""
import base64
import contextlib
import json
import os
import sys
import traceback
from pathlib import Path


def verify_runtime():
    if os.getuid() != 65534 or os.getgid() != 65534:
        raise RuntimeError("runner identity")
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    if status.get("NoNewPrivs", "").strip() != "1" or int(status.get("CapEff", "1"), 16) != 0 or status.get("Seccomp", "").strip() != "2":
        raise RuntimeError("runner privilege")
    # Private cgroup namespace exposes the container's own configured limits.
    cgroup = Path("/sys/fs/cgroup")
    if int((cgroup / "memory.max").read_text()) > 268435456 or int((cgroup / "pids.max").read_text()) > 32:
        raise RuntimeError("runner quotas")
    quota, period = (cgroup / "cpu.max").read_text().split()
    if int(quota) * 2 > int(period) or (cgroup / "memory.swap.max").read_text().strip() != "0":
        raise RuntimeError("runner quotas")
    if set(os.listdir("/sys/class/net")) - {"lo"}:
        raise RuntimeError("runner network")
    # Only expected kernel filesystems, runtime-generated standard files and
    # the bounded scratch directory are allowed as mount targets.
    allowed = {"/", "/proc", "/sys", "/sys/fs/cgroup", "/dev", "/dev/pts",
               "/dev/shm", "/dev/mqueue", "/tmp", "/etc/hosts", "/etc/hostname",
               "/etc/resolv.conf", "/run/.containerenv", "/sys/firmware",
               "/sys/devices/virtual/powercap", "/sys/kernel/security", "/sys/fs/selinux"}
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split()
        target = fields[4]
        if target not in allowed and not target.startswith("/proc/"):
            raise RuntimeError("unexpected mount")
        if target == "/" and "ro" not in fields[5].split(","):
            raise RuntimeError("writable root")
    if not (os.statvfs("/tmp").f_blocks * os.statvfs("/tmp").f_frsize <= 16777216):
        raise RuntimeError("scratch size")


def main():
    try:
        verify_runtime()
    except Exception:
        print('{"error":"Runtime isolation verification failed."}')
        return 1
    try:
        request = json.load(sys.stdin)
        documents = request["documents"]
        operations = []

        def add(op):
            if len(operations) >= 20:
                raise ValueError("Too many operations")
            operations.append(op)

        def create(title, content):
            add({"action": "create", "title": title, "content": content})
            return {"output_index": len(operations)-1}

        def update(note_id, *, title=None, content=None, move=False):
            op = {"action": "update", "note_id": note_id}
            if title is not None:
                op["title"] = title
            if content is not None:
                op["content"] = content
            if move:
                op["move"] = move
            add(op)

        def merge(source_ids, title, content):
            add({"action": "merge", "source_ids": list(source_ids), "title": title, "content": content})
            return {"output_index": len(operations)-1}

        def split(source_id, title, content):
            add({"action": "split", "source_ids": [source_id], "title": title, "content": content})
            return {"output_index": len(operations)-1}

        def attach(note_id, filename, data):
            if isinstance(data, str):
                data = data.encode("utf-8")
            if not isinstance(data, bytes) or not 1 <= len(data) <= 131072:
                raise ValueError("Invalid generated file size or data")
            target=note_id if isinstance(note_id,dict) and set(note_id)=={"output_index"} else {"note_id": note_id}
            add({"action": "attach", **target, "filename": filename,
                 "data_base64": base64.b64encode(data).decode("ascii")})

        namespace = {"__name__": "__notes_script__", "documents": documents,
                     "create": create, "update": update, "merge": merge, "split": split, "attach": attach}
        # Arbitrary Python only executes inside the verified container.
        # Stdout is the untrusted JSON proposal channel; ordinary prints go
        # to the separately bounded stderr channel.
        with contextlib.redirect_stdout(sys.stderr):
            exec(compile(request["script"], "<notes-script>", "exec"), namespace, namespace)
        print(json.dumps({"operations": operations}, ensure_ascii=True, allow_nan=False))
        return 0
    except BaseException as exc:
        frames = traceback.extract_tb(exc.__traceback__)
        line = next((frame.lineno for frame in reversed(frames) if frame.filename == "<notes-script>"), None)
        if isinstance(exc, SyntaxError):
            line = exc.lineno
        # Do not expose exception strings, host paths or document fragments.
        print(json.dumps({"error": "Script failed" + (f" at line {line}." if line else ".")}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
