import json
from pathlib import Path
from notes_app import create_app

def test_v3_opt_in_preserves_v2_and_proxy(tmp_path, monkeypatch):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    assert client.get('/').status_code == 200
    static=tmp_path/'static'
    (static/'v3').mkdir(parents=True)
    monkeypatch.setattr(app,'static_folder',str(static))
    assert client.get('/v3').status_code==503
    (static/'v3'/'manifest.json').write_text(json.dumps({'src/main.tsx':{'file':'assets/index.js','css':['assets/index.css']}}))
    response=client.get('/v3',headers={'X-Forwarded-Prefix':'/apps/notes'})
    assert response.status_code==200
    html=response.get_data(as_text=True)
    assert '<base href="/apps/notes/">' in html
    assert '/apps/notes/static/v3/assets/index.js' in html
    assert '/apps/notes/static/v3/assets/index.css' in html

def test_existing_note_api_and_v3_version_guard(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    inbox=client.get('/api/notebooks').json[0]
    assert inbox['name']=='Inbox'
    n=client.post('/api/notes',json={'title':'Legacy','content':'Original','notebook_id':inbox['id']}).json
    path=f"/api/notes/{n['id']}"
    changed=client.patch(path,json={'content':'New','expected_updated_at':n['updated_at'],'force_revision':True})
    assert changed.status_code==200
    stale=client.patch(path,json={'content':'Stale','expected_updated_at':n['updated_at']})
    assert stale.status_code==409
    assert client.get(path).json['content']=='New'
    assert any(v['content']=='Original' for v in client.get(path+'/versions').json)
    # A normal v2 request remains valid, with existing Markdown storage.
    assert client.patch(path,json={'content':'V2 edit'}).status_code==200
    assert client.get(path).json['content']=='V2 edit'
