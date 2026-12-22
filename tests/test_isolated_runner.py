"""Host protocol and fail-closed tests. No arbitrary script executes on host."""
import json
import os
import sys
from io import StringIO
from pathlib import Path

import pytest

from notes_app import create_app
from notes_app import isolated_runner as runner
from notes_app import isolated_payload
from notes_app.models import Note, AiOperationPlan, db
from notes_app.ai_operations import OperationError
from test_ai_operations import note, target, apply, undo
from test_dictionary import fixture
from test_workspaces import config, HEADERS, URL as BOOTSTRAP

IMAGE="sha256:"+"a"*64
URL="/api/v3/scripts/isolated/preview"
STATUS="/api/v3/scripts/isolated/status"


def enabled(tmp_path):
    app=create_app({**config(tmp_path),"NOTES_SCRIPT_RUNNER_ENABLED":"1","NOTES_SCRIPT_RUNNER_IMAGE":IMAGE})
    c=app.test_client()
    assert c.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    return app,c


def request(c,source,ids=(),dest=None,confirm=True,headers=HEADERS):
    return c.post(URL,json={"script":source,"note_ids":list(ids),"destination":dest,"confirm_preview":confirm},headers=headers)


def test_configuration_default_and_owner_gate(tmp_path):
    app=fixture(tmp_path);c=app.test_client()
    assert c.get(STATUS).json["configured"] is False
    assert request(c,"create('x','y')",headers={}).status_code==503
    app.config.update(NOTES_SCRIPT_RUNNER_ENABLED="1",NOTES_SCRIPT_RUNNER_IMAGE=IMAGE)
    assert c.get(STATUS).json["configured"] is False # legacy remains blocked
    a,c=enabled(tmp_path/"owner")
    assert c.get(STATUS,headers=HEADERS).json=={"configured":True,"runtime":runner.RUNTIME,"image":IMAGE}
    assert c.get(STATUS).status_code in (401,403)
    assert request(c,"pass",headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    assert request(c,"pass",confirm=False).status_code==400
    a.config["NOTES_SCRIPT_RUNNER_IMAGE"]="python:latest"
    assert c.get(STATUS,headers=HEADERS).json["configured"] is False
    assert request(c,"pass").status_code==503


def test_strict_command_and_image():
    prefix=[runner.PODMAN,"--remote=false","--hooks-dir=/private/empty"]
    cmd=runner.command(prefix,"notes-script-fixture",IMAGE,"trusted bootstrap")
    assert cmd[:len(prefix)]==prefix
    for flag in ("--pull=never","--network=none","--user=65534:65534","--cap-drop=ALL",
                 "--security-opt=no-new-privileges","--read-only","--read-only-tmpfs=false",
                 "--image-volume=ignore","--no-healthcheck","--unsetenv-all","--http-proxy=false",
                 "--pids-limit=32","--memory=256m","--memory-swap=256m","--cpus=0.5",
                 "--timeout=20","--log-driver=none","--cgroupns=private","--userns=nomap"):
        assert flag in cmd
    assert not any(x.startswith(("--volume","--mount","--privileged","--device","--env-host")) for x in cmd)
    assert cmd[-5:]==[IMAGE,"-I","-B","-c","trusted bootstrap"]
    with pytest.raises(runner.RunnerError):runner.command(prefix,"fixture","python:latest","bootstrap")


@pytest.mark.parametrize("bad",[
    {"host":{"security":{"rootless":False,"seccompEnabled":True},"cgroupVersion":"v2","cgroupControllers":["cpu","memory","pids"]}},
    {"host":{"security":{"rootless":True,"seccompEnabled":False},"cgroupVersion":"v2","cgroupControllers":["cpu","memory","pids"]}},
    {"host":{"security":{"rootless":True,"seccompEnabled":True},"cgroupVersion":"v1","cgroupControllers":["cpu","memory","pids"]}},
    {"host":{"security":{"rootless":True,"seccompEnabled":True},"cgroupVersion":"v2","cgroupControllers":["cpu"]}},
    {},
])
def test_preflight_refuses_unverified_host(monkeypatch,bad):
    monkeypatch.setattr(runner,"bounded_process",lambda *a,**kw:(0,json.dumps(bad).encode()))
    with pytest.raises(runner.RunnerError):runner.preflight(["podman"],{})


@pytest.mark.skipif(sys.platform!="linux",reason="Linux pipe and process group implementation")
def test_bounded_process_cap_timeout_and_input():
    # Trusted synthetic child processes, not user scripts or container fallback.
    cmd=[sys.executable,"-c","import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"]
    data=b"x"*150000
    assert runner.bounded_process(cmd,data,{},3)==(0,data)
    with pytest.raises(runner.RunnerError,match="output limit"):
        runner.bounded_process([sys.executable,"-c","import sys; sys.stderr.write('x'*100000)"],b"",{},3,1024)
    with pytest.raises(runner.RunnerError,match="timed out"):
        runner.bounded_process([sys.executable,"-c","import time; time.sleep(5)"],b"",{},0.1)


def test_container_payload_guard_and_sdk(monkeypatch,capsys):
    # Only trusted fixed test fixtures run locally. The production bootstrap
    # refuses this host unless the containment guard succeeds.
    def fail():raise RuntimeError()
    monkeypatch.setattr(isolated_payload,"verify_runtime",fail)
    monkeypatch.setattr(sys,"stdin",StringIO('{"script":"create(\\"x\\",\\"y\\")","documents":[]}'))
    assert isolated_payload.main()==1
    assert json.loads(capsys.readouterr().out)["error"]=="Runtime isolation verification failed."
    monkeypatch.setattr(isolated_payload,"verify_runtime",lambda:None)
    script='import re\nupdate(1,content=re.sub("OLD","NEW",documents[0]["content"]))\nprint("fixture log")'
    monkeypatch.setattr(sys,"stdin",StringIO(json.dumps({"script":script,"documents":[{"id":1,"content":"OLD"}]})))
    assert isolated_payload.main()==0
    output=capsys.readouterr()
    assert json.loads(output.out)=={"operations":[{"action":"update","note_id":1,"content":"NEW"}]}
    assert "fixture log" in output.err


def test_preview_apply_undo_and_stale(tmp_path,monkeypatch):
    app,c=enabled(tmp_path)
    a=note(c,"One","Original",headers=HEADERS)
    b=note(c,"Hidden","UNSELECTED",headers=HEADERS)
    dst=target(c,headers=HEADERS)
    def simulate(source,snapshot,image):
        assert "UNSELECTED" not in str(snapshot)
        assert image==IMAGE and source=="import re"
        return runner.decode_result(json.dumps({"operations":[
            {"action":"update","note_id":a["id"],"content":"Modified"},
            {"action":"create","title":"Report","content":"# Report"}]}).encode(),0,snapshot)
    monkeypatch.setattr(runner,"run",simulate)
    r=request(c,"import re",[a["id"]],dst)
    assert r.status_code==201,r.json
    p=r.json
    assert p["plan"]["origin"]["image"]==IMAGE
    assert p["plan"]["origin"]["runtime"]==runner.RUNTIME
    assert c.get(f"/api/notes/{a['id']}",headers=HEADERS).json["content"]=="Original"
    assert apply(c,p,headers=HEADERS,confirm=False).status_code==400
    r=apply(c,p,headers=HEADERS);assert r.status_code==200,r.json
    assert r.json["result"][0]["origin"]["image"]==IMAGE
    assert c.get(f"/api/notes/{a['id']}",headers=HEADERS).json["content"]=="Modified"
    assert c.post("/api/v3/ai/plans/"+p["id"]+"/undo",json={"digest":p["digest"],"confirm":True},headers=HEADERS).json["status"]=="undone"
    p=request(c,"import re",[a["id"]],dst).json
    c.patch(f"/api/notes/{a['id']}",json={"content":"Manual"},headers=HEADERS)
    assert apply(c,p,headers=HEADERS).status_code==409
    assert c.get(f"/api/notes/{b['id']}",headers=HEADERS).json["content"]=="UNSELECTED"


@pytest.mark.parametrize("value",[
    {"operations":[{"action":"update","note_id":999,"content":"No"}]},
    {"operations":[{"action":"section_create","name":"No"}]},
    {"operations":[{"action":"delete","note_id":1}]},
    {"operations":[{"action":"create","title":"No","content":"x"*24001}]},
    {"operations":[{"action":"create","title":"No","content":"x","notebook_id":7}]},
])
def test_untrusted_output_allowlist(value):
    with pytest.raises(OperationError):
        runner.decode_result(json.dumps(value).encode(),0,{"sources":{"1":{"id":1,"title":"One","content":"Old"}},"destination":{"notebook_id":1}})


def test_host_stages_only_selected_values_and_cleanup(tmp_path,monkeypatch):
    # Fixture Flask application with separate instance dir, no DB access.
    from flask import Flask
    app=Flask(__name__,instance_path=str(tmp_path))
    monkeypatch.setattr(runner,"host_environment",lambda:{"PATH":"/usr/bin:/bin"})
    monkeypatch.setattr(runner,"preflight",lambda *a:None)
    calls=[]
    def process(cmd,data,env,timeout,*args):
        calls.append(cmd)
        assert "NOTES_SECRET_KEY" not in env
        if "run" in cmd:
            payload=json.loads(data)
            assert payload=={"script":"FIXTURE","documents":[{"id":1,"title":"One","content":"Old"}]}
            return 0,b'{"operations":[{"action":"create","title":"Output","content":"New"}]}'
        assert cmd[-4:-1]==["rm","--force","--ignore"]
        return 0,b""
    monkeypatch.setattr(runner,"bounded_process",process)
    snapshot={"sources":{"1":{"id":1,"title":"One","content":"Old","attachment":"never","location":{"notebook_id":4}}},"destination":{"notebook_id":1}}
    with app.app_context():
        assert runner.run("FIXTURE",snapshot,IMAGE)[0]["content"]=="New"
    assert calls[1][-1]==calls[0][calls[0].index("--name")+1]
    def cleanup_failure(cmd,data,*args):
        if "run" in cmd:raise runner.RunnerError("timeout",408)
        return 1,b""
    monkeypatch.setattr(runner,"bounded_process",cleanup_failure)
    with app.app_context():
        with pytest.raises(runner.RunnerError,match="cleanup could not be verified"):
            runner.run("FIXTURE",snapshot,IMAGE)
        assert (tmp_path/"isolated-script-runner.blocked").exists()
        with pytest.raises(runner.RunnerError,match="blocked pending"):
            runner.run("FIXTURE",snapshot,IMAGE)
