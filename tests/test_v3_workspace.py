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


def test_navigation_metadata_pagination_and_visibility(tmp_path):
    from datetime import datetime
    from notes_app.models import db, Note, Notebook
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    with app.app_context():
        inbox=Notebook.query.filter_by(name="Inbox").one()
        other=Notebook(name="Fixture notebook")
        db.session.add(other)
        db.session.flush()
        for i in range(252):
            db.session.add(Note(title=f"Fixture {i}", content="Synthetic private body", notebook_id=inbox.id if i%2==0 else other.id))
        db.session.add(Note(title="Archived fixture", content="Synthetic", notebook_id=inbox.id, archived=True))
        db.session.add(Note(title="Deleted fixture", content="Synthetic", notebook_id=inbox.id, deleted_at=datetime.utcnow()))
        db.session.commit()
    c=app.test_client()
    first=c.get('/api/v3/navigation').json
    assert len(first['items'])==250
    assert first['next_after']==first['items'][-1]['id']
    second=c.get('/api/v3/navigation',query_string={'after':first['next_after']}).json
    assert len(second['items'])==2 and second['next_after'] is None
    items=first['items']+second['items']
    assert len({n['id'] for n in items})==252
    assert len({n['notebook_id'] for n in items})==2
    assert all(set(n)=={'id','title','notebook_id','updated_at'} for n in items)
    assert all(n['title'].startswith('Fixture ') for n in items)
    assert c.get('/api/v3/navigation?after=-1').status_code==400
    assert c.get('/api/v3/navigation?after=9999999999999999999').status_code==400
