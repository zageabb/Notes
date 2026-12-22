"""Opt-in rootless Podman document preview, with no host execution fallback."""
import hashlib
import json
import os
import re
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from flask import current_app
from . import ai_operations as plans
from .acl import workspace_id
from .models import db

RUNTIME = "notes-podman-python-1"
PODMAN = "/usr/bin/podman"
IMAGE = re.compile(r"sha256:[0-9a-f]{64}\Z")
MAX_SCRIPT = 12000
MAX_OUTPUT = 1_048_576
WALL_SECONDS = 25

class RunnerError(plans.OperationError):
    pass


def configured():
    """Configuration only, not a claim that runtime acceptance passed."""
    image=current_app.config.get("NOTES_SCRIPT_RUNNER_IMAGE")
    return (current_app.config.get("NOTES_SCRIPT_RUNNER_ENABLED") == "1"
            and current_app.config.get("NOTES_AUTH_MODE") == "uda-owner"
            and workspace_id() is not None
            and isinstance(image,str) and IMAGE.fullmatch(image) is not None)


def status():
    return {"configured": configured(), "runtime": RUNTIME,
            "image": current_app.config["NOTES_SCRIPT_RUNNER_IMAGE"] if configured() else None}


def host_environment():
    # No inherited app settings, proxies, remote connection settings, or
    # arbitrary Podman environment overrides. The service account must own
    # its local rootless storage and runtime directory.
    if sys.platform != "linux" or os.getuid() == 0 or not os.path.isfile(PODMAN):
        raise RunnerError("A local non-root Linux Podman runtime is required.",503)
    import pwd
    uid = os.getuid()
    home = Path(pwd.getpwuid(uid).pw_dir)
    runtime = Path(f"/run/user/{uid}")
    try:
        info = runtime.stat()
        mounts = home / ".config/containers/mounts.conf"
        mount_stat = mounts.lstat()
        if (info.st_uid != uid or not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077
            or not stat.S_ISREG(mount_stat.st_mode) or mount_stat.st_uid != uid
            or mount_stat.st_size != 0 or mount_stat.st_mode & 0o022):
            raise ValueError()
    except (OSError, ValueError):
        raise RunnerError("Rootless runtime and an empty private mounts.conf must be prepared by the administrator.",503) from None
    return {"PATH":"/usr/bin:/bin","HOME":str(home),"XDG_RUNTIME_DIR":str(runtime),
            "XDG_CONFIG_HOME":str(home/".config"),"LANG":"C.UTF-8",
            "DBUS_SESSION_BUS_ADDRESS":f"unix:path={runtime}/bus"}


def bounded_process(command, data, env, timeout, max_output=MAX_OUTPUT):
    """Drain both output channels and write stdin with one wall clock and cap."""
    try:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, env=env, cwd="/", start_new_session=True)
    except OSError:
        raise RunnerError("Isolated runtime could not start.",503) from None
    selector=selectors.DefaultSelector()
    buffers={"stdout":bytearray(), "stderr":bytearray()}
    sent=0
    deadline=time.monotonic()+timeout
    try:
        for name in ("stdout","stderr"):
            stream=getattr(process,name)
            os.set_blocking(stream.fileno(),False)
            selector.register(stream,selectors.EVENT_READ,name)
        os.set_blocking(process.stdin.fileno(),False)
        if data:selector.register(process.stdin,selectors.EVENT_WRITE,"stdin")
        else:process.stdin.close()
        while selector.get_map():
            remaining=deadline-time.monotonic()
            if remaining<=0:raise RunnerError("Isolated runtime timed out.",408)
            for key,_ in selector.select(remaining):
                stream,name=key.fileobj,key.data
                if name=="stdin":
                    try:sent+=os.write(stream.fileno(),data[sent:sent+65536])
                    except BlockingIOError:continue
                    except BrokenPipeError:sent=len(data)
                    if sent==len(data):selector.unregister(stream);stream.close()
                else:
                    try:chunk=os.read(stream.fileno(),65536)
                    except BlockingIOError:continue
                    if not chunk:selector.unregister(stream);stream.close();continue
                    if len(buffers["stdout"])+len(buffers["stderr"])+len(chunk)>max_output:
                        raise RunnerError("Isolated runtime output limit exceeded.",400)
                    buffers[name].extend(chunk)
        try:code=process.wait(timeout=max(0,deadline-time.monotonic()))
        except subprocess.TimeoutExpired:raise RunnerError("Isolated runtime timed out.",408) from None
        return code,bytes(buffers["stdout"])
    finally:
        selector.close()
        if process.poll() is None:
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:pass
        for stream in (process.stdin,process.stdout,process.stderr):
            if not stream.closed:stream.close()


def preflight(prefix, env):
    code,raw=bounded_process(prefix+["info","--format=json"],b"",env,8)
    try:
        host=json.loads(raw)["host"]
        valid=(not code and host["security"]["rootless"] is True
               and host["security"]["seccompEnabled"] is True
               and host["cgroupVersion"]=="v2"
               and {"cpu","memory","pids"}<=set(host["cgroupControllers"]))
    except (ValueError,TypeError,KeyError,RecursionError):
        valid=False
    if not valid:
        raise RunnerError("Rootless Podman with seccomp and delegated cgroup v2 limits is required.",503)


def command(prefix, name, image, bootstrap):
    if not IMAGE.fullmatch(image):raise RunnerError("An approved immutable local image ID is required.",503)
    return prefix+["run","--rm","--interactive","--name",name,"--pull=never",
        "--network=none","--ipc=private","--pid=private","--uts=private","--cgroupns=private",
        "--userns=nomap","--user=65534:65534","--cap-drop=ALL","--security-opt=no-new-privileges",
        "--read-only","--read-only-tmpfs=false","--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777",
        "--image-volume=ignore","--no-healthcheck","--no-hosts","--http-proxy=false",
        "--unsetenv-all","--env=HOME=/tmp","--env=PATH=/usr/local/bin:/usr/bin:/bin",
        "--workdir=/tmp","--pids-limit=32","--memory=256m","--memory-swap=256m","--cpus=0.5",
        "--ulimit=nofile=64:64","--timeout=20","--stop-timeout=1","--log-driver=none",
        "--entrypoint=/usr/local/bin/python",image,"-I","-B","-c",bootstrap]


def decode_result(raw, code, snapshot):
    # Every byte from the runner is untrusted, including from its bootstrap.
    if len(raw)>MAX_OUTPUT:raise RunnerError("Isolated runtime output limit exceeded.")
    try:
        value=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):
        raise RunnerError("Isolated runtime did not return a valid proposal.",400) from None
    if code:
        error=value.get("error","") if isinstance(value,dict) else ""
        if isinstance(error,str) and (error=="Runtime isolation verification failed." or re.fullmatch(r"Script failed(?: at line [0-9]{1,6})?\.",error)):
            raise RunnerError(error,503 if error.startswith("Runtime") else 400)
        raise RunnerError("Isolated runtime failed. No changes were made.",400)
    from .generated_files import is_file_batch, normalize_batch
    if isinstance(value, dict) and set(value) == {"operations"} and is_file_batch(value["operations"]):
        return normalize_batch(value["operations"], snapshot)
    if not isinstance(value,dict) or not isinstance(value.get("operations"),list) or any(
        not isinstance(op,dict) or op.get("action") not in ("create","update","merge","split") for op in value["operations"]):
        raise RunnerError("Only document create, update, merge and split proposals are supported.")
    return plans.normalize_operations(value,snapshot)


def run(source,snapshot,image):
    env=host_environment()
    # No user-controlled paths, mount flags, environment or shell command.
    # Use explicit minimal engine configuration, disable configured hooks,
    # and refuse default automatic host mounts in host_environment().
    import fcntl
    root=Path(current_app.instance_path)
    lock_path=root/"isolated-script-runner.lock"
    fd=os.open(lock_path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RunnerError("Another isolated preview is running. Try again later.",409) from None
        blocked=root/"isolated-script-runner.blocked"
        if blocked.exists():raise RunnerError("Isolated runtime is blocked pending administrator cleanup verification.",503)
        with tempfile.TemporaryDirectory(prefix="notes-runner-",dir=root) as tmp:
            temp=Path(tmp)
            conf=temp/"containers.conf"
            conf.write_text("[containers]\n[engine]\n",encoding="utf-8")
            hooks=temp/"hooks";hooks.mkdir(mode=0o700)
            env["CONTAINERS_CONF"]=str(conf)
            prefix=[PODMAN,"--remote=false","--hooks-dir="+str(hooks)]
            preflight(prefix,env)
            name="notes-script-"+uuid.uuid4().hex
            bootstrap=Path(__file__).with_name("isolated_payload.py").read_text(encoding="utf-8")
            payload=json.dumps({"script":source,"documents":[
                {key:record[key] for key in ("id","title","content")} for record in snapshot["sources"].values()
            ]},ensure_ascii=True).encode("ascii")
            try:
                code,raw=bounded_process(command(prefix,name,image,bootstrap),payload,env,WALL_SECONDS)
            finally:
                # --rm handles normal exit; explicit exact-name cleanup handles
                # timeout/output cutoff. Runtime also has independent 20s kill.
                try:cleanup,_=bounded_process(prefix+["rm","--force","--ignore",name],b"",env,6)
                except RunnerError:cleanup=1
                if cleanup:
                    blocked.touch(mode=0o600)
                    raise RunnerError("Isolated runtime cleanup could not be verified. Contact the administrator.",503)
            return decode_result(raw,code,snapshot)
    finally:os.close(fd)


def preview(data):
    if not configured():
        raise RunnerError("Isolated Python is not enabled for this authenticated workspace.",503)
    if not isinstance(data,dict) or set(data) not in ({"note_ids","destination","script","confirm_preview"},{"note_ids","destination","script","confirm_preview","saved_script"}) or data["confirm_preview"] is not True:
        raise RunnerError("Explicitly approve isolated script execution for preview.")
    source=plans.clean(data["script"],MAX_SCRIPT,"script")
    image=current_app.config["NOTES_SCRIPT_RUNNER_IMAGE"]
    plans.lock()
    from .script_library import provenance
    reference=provenance(data["saved_script"],source,"isolated") if "saved_script" in data else {}
    snapshot=plans.capture(data["note_ids"],data["destination"])
    db.session.rollback()
    ops=run(source,snapshot,image)
    return plans.store_plan(snapshot,ops,origin={"kind":"script","runtime":RUNTIME,**reference,
        "image":image,"script_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest()})
