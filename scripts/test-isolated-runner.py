#!/usr/bin/env python3
"""Independent acceptance with synthetic fixtures; no Notes DB or live files.

Run as the intended Notes non-root service account, with an already approved
local immutable Python image ID. Never downloads an image or enables Notes.
"""
import argparse
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flask import Flask
from notes_app.isolated_runner import IMAGE, run
from notes_app.ai_operations import OperationError

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image",required=True,help="Approved local image ID, sha256:<64 hex>")
    args=parser.parse_args()
    if not IMAGE.fullmatch(args.image):parser.error("A local immutable image ID is required.")
    snapshot={"sources":{"1":{"id":1,"title":"Fixture","content":"OLD fixture"}},
              "destination":{"notebook_id":1,"section_id":None}}
    with tempfile.TemporaryDirectory(prefix="notes-runner-acceptance-") as tmp:
        app=Flask(__name__,instance_path=tmp)
        with app.app_context():
            ops=run(
                'import re\nfrom pathlib import Path\n'
                'assert not Path("/workspace").exists()\n'
                'Path("/tmp/fixture.txt").write_text("scratch")\n'
                'assert Path("/tmp/fixture.txt").read_text()=="scratch"\n'
                'update(1,content=re.sub("OLD","NEW",documents[0]["content"]))',
                snapshot,args.image)
            assert ops==[{"action":"update","note_id":1,"content":"NEW fixture"}],ops
            ops=run('from pathlib import Path\nassert not Path("/tmp/fixture.txt").exists()\ncreate("Fixture","Fresh scratch")',snapshot,args.image)
            assert ops[0]["content"]=="Fresh scratch"
            ops=run('from pathlib import Path\nPath("/tmp/report.txt").write_text("Generated fixture")\nattach(1,"report.txt",Path("/tmp/report.txt").read_bytes())',snapshot,args.image)
            import base64
            assert ops[0]["action"]=="attach" and base64.b64decode(ops[0]["data_base64"])==b"Generated fixture"

            ops=run('out=create("New","Body")\nattach(out,"report.txt","Generated fixture")',snapshot,args.image)
            assert ops[0]["action"]=="create" and ops[1]["output_index"]==0

            for script,expected in (('update(999999,content="Unselected")',"selected document"),
                           ('print("x"*1100000)\ncreate("Overflow","invalid")',"output limit"),
                           ('import time\ntime.sleep(35)\ncreate("Timeout","invalid")',None)):
                start=time.monotonic()
                try:run(script,snapshot,args.image)
                except OperationError as exc:
                    if expected:assert expected in str(exc),str(exc)
                    else:assert 18<=time.monotonic()-start<45,"Timeout did not enforce expected wall clock."
                else:raise AssertionError("Expected runtime or proposal refusal")
            assert run('create("Fixture","After cleanup")',snapshot,args.image)[0]["content"]=="After cleanup"
    print("PASS rootless isolated runtime, imports, staged documents, scratch isolation, validation, output and timeout cleanup")

if __name__=="__main__":
    main()
