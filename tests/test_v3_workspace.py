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
    assert all(set(n)=={'id','title','notebook_id','section_id','updated_at'} for n in items)
    assert all(n['title'].startswith('Fixture ') for n in items)
    assert c.get('/api/v3/navigation?after=-1').status_code==400
    assert c.get('/api/v3/navigation?after=9999999999999999999').status_code==400


def test_markdown_import_creates_editable_searchable_documents_without_overwriting(tmp_path):
    from io import BytesIO
    from notes_app.models import db, Note, Attachment
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    c=app.test_client()
    inbox=c.get('/api/notebooks').json[0]
    notebook=c.post('/api/notebooks',json={'name':'Imported Markdown'}).json
    original=c.post('/api/notes',json={'title':'Technical Guide','content':'Existing untouched','notebook_id':notebook['id']}).json
    source='---\r\ntitle: Z\r\n---\r\n# Heading\r\n\r\nuniqueimportneedle café\r\n\r\n| A | B |\r\n| --- | --- |\r\n| 1 | 2 |\r\n\r\n```mermaid\r\nflowchart LR\r\n A-->B\r\n```\r\n'
    response=c.post('/api/v3/import/markdown',data={
        'notebook_id':str(notebook['id']),
        'files':[(BytesIO(b'\xef\xbb\xbf'+source.encode()),'Technical Guide.MD'),
                 (BytesIO(b'# Second\n\n[relative](image.png)\n'),'../somewhere/Second.markdown')]
    },content_type='multipart/form-data')
    assert response.status_code==201
    result=response.json
    assert result['notebook']==notebook
    assert [n['title'] for n in result['imported']]==['Technical Guide','Second']
    imported=result['imported'][0]['id']
    assert imported!=original['id']
    stored=c.get(f'/api/notes/{imported}').json
    assert stored['content']==source
    assert stored['notebook_id']==notebook['id']
    assert c.get(f"/api/notes/{original['id']}").json['content']=='Existing untouched'
    assert any(n['id']==imported for n in c.get('/api/search?q=uniqueimportneedle').json)
    assert any(n['id']==imported for n in c.get('/api/v3/navigation').json['items'])
    render=c.post('/api/markdown/render',json={'content':stored['content']}).json['html']
    assert '<table>' in render and 'language-mermaid' in render
    assert c.get('/').status_code==200
    assert c.get(f'/export/note/{imported}.md').status_code==200
    edited=c.patch(f'/api/notes/{imported}',json={'content':source+'Extra','expected_updated_at':stored['updated_at']})
    assert edited.status_code==200
    assert any(r['content']==source for r in c.get(f'/api/notes/{imported}/versions').json)
    empty=c.post('/api/v3/import/markdown',data={'files':(BytesIO(b''),'Empty.md')},content_type='multipart/form-data')
    assert empty.status_code==201
    assert empty.json['notebook']==inbox
    assert c.get(f"/api/notes/{empty.json['imported'][0]['id']}").json['content']==''
    with app.app_context():
        assert Note.query.count()==4 and Attachment.query.count()==0
    uploads=tmp_path/'uploads'
    assert not any(uploads.iterdir())


def test_markdown_import_rejects_invalid_batches_atomically(tmp_path, monkeypatch):
    from io import BytesIO
    from notes_app.models import Note
    import notes_app.routes as routes
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    c=app.test_client()
    def upload(files, notebook=''):
        return c.post('/api/v3/import/markdown',data={'notebook_id':notebook,'files':[(BytesIO(data),name) for name,data in files]},content_type='multipart/form-data')
    good=('Good.md',b'# Good')
    assert upload([]).status_code==400
    assert upload([good,('bad.pdf',b'bad')]).status_code==400
    assert upload([good,('bad.md',b'\xff')]).status_code==400
    assert upload([good,('bad.md',b'ab\x00cd')]).status_code==400
    assert upload([good],notebook='99999999').status_code==400
    assert upload([good],notebook='-1').status_code==400
    assert upload([good],notebook='9999999999999999999').status_code==400
    assert upload([good]*26).status_code==400
    monkeypatch.setattr(routes,'MAX_MARKDOWN_IMPORT_FILE_BYTES',10)
    monkeypatch.setattr(routes,'MAX_MARKDOWN_IMPORT_BATCH_BYTES',12)
    assert upload([good,('Large.md',b'x'*11)]).status_code==413
    assert upload([good,('Batch.markdown',b'x'*7)]).status_code==413
    with app.app_context():
        assert Note.query.count()==0


def test_markdown_import_rolls_back_failed_commit(tmp_path, monkeypatch):
    from io import BytesIO
    from sqlalchemy.exc import SQLAlchemyError
    from notes_app.models import db, Note
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    c=app.test_client()
    def fail_commit():
        raise SQLAlchemyError("synthetic commit failure")
    monkeypatch.setattr(db.session,"commit",fail_commit)
    response=c.post('/api/v3/import/markdown',data={
        'files':[(BytesIO(b'# First'),'First.md'),(BytesIO(b'# Second'),'Second.md')]
    },content_type='multipart/form-data')
    assert response.status_code==500
    assert 'No files were imported' in response.json['error']
    with app.app_context():
        assert Note.query.count()==0


def test_markdown_table_alignment_is_rendered_without_arbitrary_styles():
    from notes_app.services import render_markdown
    html = render_markdown("| Left | Middle | Right |\n| :--- | :---: | ---: |\n| x | y | z |")
    assert '<th align="left">Left</th>' in html
    assert '<th align="center">Middle</th>' in html
    assert '<td align="right">z</td>' in html
    unsafe = render_markdown('<table><tr><td align="evil" style="position:fixed" onclick="alert(1)">test</td></tr></table>')
    assert 'align="evil"' not in unsafe and 'style=' not in unsafe and 'onclick=' not in unsafe


def test_technical_fences_preserve_tex_and_dot_as_safe_source():
    from notes_app.services import render_markdown
    source = r'\frac{V}{I}=R'
    html = render_markdown("~~~math\n" + source + "\n~~~\n\n~~~dot\ndigraph G { A -> B; }\n~~~\n\n~~~python\n<script>bad()</script>\n~~~")
    assert 'class="language-math"' in html and source in html
    assert 'class="language-dot"' in html and 'digraph G { A -&gt; B; }' in html
    assert '<script>' not in html and '&lt;script&gt;bad()&lt;/script&gt;' in html


def test_rewrite_stream_stale_guard_context_and_no_mutation(tmp_path, monkeypatch):
    from notes_app import services
    import requests
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    note=client.post('/api/notes',json={'title':'Fixture','content':'Original'}).json
    calls=[]
    monkeypatch.setattr(services,'load_ai_settings',lambda:{"ollama_url":"http://synthetic.invalid","model":"fixture","timeout_seconds":5})
    from notes_app import routes
    monkeypatch.setattr(routes,'load_ai_settings',services.load_ai_settings)
    # The route captures a detached prompt before streaming, without persisting a proposal.
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def raise_for_status(self): pass
        def iter_content(self,chunk_size):
            yield b'{"response":"New ","done":false}\n'
            yield b'{"response":"body","done":true}\n'
    def fake_post(url,**kwargs):
        calls.append((url,kwargs))
        return FakeResponse()
    monkeypatch.setattr(requests,'post',fake_post)
    path='/api/v3/ai/rewrite-stream'
    data={'skill':'rewrite','note_id':note['id'],'expected_updated_at':note['updated_at'],'instruction':'Refine','draft_content':'Comparison body'}
    assert client.post(path,json={**data,'expected_updated_at':'stale'}).status_code==409
    assert client.post(path,json={**data,'draft_content':False}).status_code==400
    assert client.post(path,json={**data,'skill':'ste_rewrite'}).status_code==400
    assert not calls
    response=client.post(path,json=data,buffered=True)
    assert response.status_code==200
    assert response.mimetype=='application/x-ndjson'
    assert response.headers['Cache-Control']=='no-store'
    events=[json.loads(line) for line in response.get_data(as_text=True).splitlines()]
    assert [e['type'] for e in events]==['delta','delta','done']
    assert events[-1]['value']=='New body'
    assert calls[0][1]['json']['stream'] is True and calls[0][1]['stream'] is True
    assert 'Original' in calls[0][1]['json']['prompt'] and 'Comparison body' in calls[0][1]['json']['prompt']
    assert client.get('/api/notes/'+str(note['id'])).json['content']=='Original'


def test_historical_comparison_metadata_scoped_detail_and_recovery_snapshot(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    original=client.post('/api/notes',json={'title':'Historical title','content':'Old body','tags':['old']}).json
    path='/api/notes/'+str(original['id'])
    current=client.patch(path,json={'title':'Current title','content':'New body','tags':['current'],'force_revision':True,'expected_updated_at':original['updated_at']}).json
    root='/api/v3/notes/'+str(original['id'])+'/history'
    query={'expected_updated_at':current['updated_at']}
    listing=client.get(root,query_string=query)
    assert listing.status_code==200 and listing.headers['Cache-Control']=='no-store'
    assert listing.json['note_id']==original['id'] and listing.json['base_version']==current['updated_at']
    rows=listing.json['revisions']
    assert len(rows)==1 and rows[0]['title']=='Historical title' and 'content' not in rows[0]
    revision_id=rows[0]['id']
    detail=client.get(root+'/'+str(revision_id),query_string=query)
    assert detail.status_code==200 and detail.headers['Cache-Control']=='no-store'
    assert detail.json['revision']['content']=='Old body'
    assert detail.json['base_version']==current['updated_at']
    assert client.get(root,query_string={'expected_updated_at':'stale'}).status_code==409
    assert client.get(root+'/'+str(revision_id),query_string={'expected_updated_at':'stale'}).status_code==409
    other=client.post('/api/notes',json={'title':'Other','content':'Unrelated'}).json
    assert client.get('/api/v3/notes/'+str(other['id'])+'/history/'+str(revision_id),query_string={'expected_updated_at':other['updated_at']}).status_code==404
    assert client.get(root+'/'+str(revision_id+10000),query_string=query).status_code==404
    assert client.get(path).json==current
    recovered=client.patch(path,json={'content':detail.json['revision']['content'],'expected_updated_at':current['updated_at'],'force_revision':True})
    assert recovered.status_code==200
    assert recovered.json['content']=='Old body' and recovered.json['title']=='Current title' and recovered.json['tags']==['current']
    assert any(v['content']=='New body' for v in client.get(path+'/versions').json)
    assert client.get(root,query_string=query).status_code==409
    assert client.post(path+'/trash').status_code==200
    trashed=client.get(path).json
    assert client.get(root,query_string={'expected_updated_at':trashed['updated_at']}).status_code==409


def test_historical_comparison_rejects_oversize_without_truncation(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    original=client.post('/api/notes',json={'title':'Large','content':'x'*200001}).json
    path='/api/notes/'+str(original['id'])
    current=client.patch(path,json={'content':'Short','force_revision':True,'expected_updated_at':original['updated_at']}).json
    root='/api/v3/notes/'+str(original['id'])+'/history'
    query={'expected_updated_at':current['updated_at']}
    revision_id=client.get(root,query_string=query).json['revisions'][0]['id']
    assert client.get(root+'/'+str(revision_id),query_string=query).status_code==413
    assert client.get(path).json['content']=='Short'
    assert client.get(path+'/versions').json[0]['content']=='x'*200001


def test_server_recovery_owner_restart_stale_conflict_and_purge(tmp_path):
    config={"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}",
            "UPLOAD_FOLDER":str(tmp_path/'uploads'),"NOTES_COMPARISON_DRAFT_DIR":str(tmp_path/'drafts'),
            "NOTES_AUTH_MODE":"uda-owner","NOTES_UDA_OWNER":"owner@example.test",
            "NOTES_UDA_ASSERTION":"a"*32,"NOTES_PUBLIC_ORIGIN":"https://notes.example.test"}
    headers={"X-Notes-Proxy-Assertion":"a"*32,"X-UDA-User":"owner@example.test","X-Notes-Request":"1"}
    client=create_app(config).test_client()
    note=client.post('/api/notes',json={'title':'Fixture','content':'Original'},headers=headers).json
    path='/api/notes/'+str(note['id'])
    draftpath='/api/v3/notes/'+str(note['id'])+'/comparison-draft'
    query={'expected_updated_at':note['updated_at']}
    payload={**query,'expected_token':None,'content':'Unfinished','incomplete':True,'history_revision':None}
    assert client.get(draftpath,query_string=query).status_code==401
    assert client.put(draftpath,json=payload,headers={k:v for k,v in headers.items() if k!='X-Notes-Request'}).status_code==403
    assert client.get(draftpath,query_string=query,headers=headers).json=={'status':'none'}
    result=client.put(draftpath,json=payload,headers=headers)
    assert result.status_code==200 and result.json['incomplete'] is True
    token=result.json['token']
    assert client.put(draftpath,json=payload,headers=headers).status_code==409
    assert client.get(path,headers=headers).json==note
    client=create_app(config).test_client()
    saved=client.get(draftpath,query_string=query,headers=headers)
    assert saved.status_code==200 and saved.json['content']=='Unfinished' and saved.headers['Cache-Control']=='no-store'
    other={**headers,'X-UDA-User':'other@example.test'}
    assert client.get(draftpath,query_string=query,headers=other).status_code==403
    legacy=create_app({**config,'NOTES_AUTH_MODE':'legacy'}).test_client()
    assert legacy.get(draftpath,query_string=query).status_code==403
    changed=client.patch(path,json={'content':'Saved elsewhere','expected_updated_at':note['updated_at']},headers=headers).json
    query={'expected_updated_at':changed['updated_at']}
    stale=client.get(draftpath,query_string=query,headers=headers).json
    assert stale['status']=='stale' and 'content' not in stale
    assert client.delete(draftpath,json={**query,'token':'wrong'},headers=headers).status_code==409
    assert client.delete(draftpath,json={**query,'token':token},headers=headers).status_code==200
    fresh=client.put(draftpath,json={**payload,**query},headers=headers)
    assert fresh.status_code==200 and list((tmp_path/'drafts').rglob('*.json'))
    assert client.post(path+'/trash',headers=headers).status_code==200
    assert client.delete(path,headers=headers).status_code==200
    assert not list((tmp_path/'drafts').rglob('*.json'))


def test_compare_documents_scoped_metadata_archive_stale_and_transfer(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    target=client.post('/api/notes',json={'title':'Target','content':'Current','tags':['target']}).json
    source=client.post('/api/notes',json={'title':'Archived 50% source','content':'Source body','tags':['source']}).json
    sourcepath='/api/notes/'+str(source['id'])
    source=client.post(sourcepath+'/archive',json={'archived':True}).json
    trashed=client.post('/api/notes',json={'title':'Trashed 50% source','content':'Private trash'}).json
    assert client.post('/api/notes/'+str(trashed['id'])+'/trash').status_code==200
    client.post('/api/notes',json={'title':'Archived 500 source','content':'Not a literal percent'})
    root='/api/v3/notes/'+str(target['id'])
    q={'expected_updated_at':target['updated_at']}
    listing=client.get(root+'/compare-candidates',query_string={**q,'q':'50%'})
    assert listing.status_code==200 and listing.headers['Cache-Control']=='no-store'
    assert [r['id'] for r in listing.json['items']]==[source['id']]
    assert listing.json['items'][0]['archived'] is True
    assert 'content' not in listing.json['items'][0] and 'preview' not in listing.json['items'][0]
    assert target['id'] not in [r['id'] for r in client.get(root+'/compare-candidates',query_string=q).json['items']]
    url=root+'/compare-documents/'+str(source['id'])
    both={**q,'expected_source_updated_at':source['updated_at']}
    response=client.get(url,query_string=both)
    assert response.status_code==200 and response.headers['Cache-Control']=='no-store'
    assert response.json['source']['content']=='Source body' and response.json['base_version']==target['updated_at']
    assert client.get(url,query_string={**both,'expected_source_updated_at':'stale'}).status_code==409
    assert client.get(url,query_string={**both,'expected_updated_at':'stale'}).status_code==409
    assert client.get(root+'/compare-documents/'+str(target['id']),query_string=both).status_code==400
    assert client.get(root+'/compare-documents/999999',query_string=both).status_code==404
    assert client.get(root+'/compare-documents/'+str(trashed['id']),query_string=both).status_code==409
    path='/api/notes/'+str(target['id'])
    assert client.get(path).json==target and client.get(sourcepath).json==source
    applied=client.patch(path,json={'content':response.json['source']['content'],'force_revision':True,**q})
    assert applied.status_code==200 and applied.json['title']=='Target' and applied.json['tags']==['target']
    assert client.get(sourcepath).json==source
    assert any(v['content']=='Current' for v in client.get(path+'/versions').json)
    assert client.get(url,query_string=both).status_code==409


def test_compare_documents_candidate_pagination_and_size_guard(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    client=app.test_client()
    target=client.post('/api/notes',json={'title':'Target','content':'Small'}).json
    root='/api/v3/notes/'+str(target['id'])
    from notes_app.models import Note, db
    with app.app_context():
        db.session.add_all([Note(title=f'Fixture {n}',content='body',notebook_id=target['notebook_id']) for n in range(51)])
        db.session.commit()
    q={'expected_updated_at':target['updated_at']}
    first=client.get(root+'/compare-candidates',query_string=q).json
    assert len(first['items'])==50 and first['next_after']==first['items'][-1]['id']
    second=client.get(root+'/compare-candidates',query_string={**q,'after':first['next_after']}).json
    assert len(second['items'])==1 and second['next_after'] is None
    assert second['items'][0]['id']>first['next_after']
    assert client.get(root+'/compare-candidates',query_string={**q,'after':'-1'}).status_code==400
    large=client.post('/api/notes',json={'title':'Large','content':'x'*200001}).json
    assert client.get(root+'/compare-documents/'+str(large['id']),query_string={**q,'expected_source_updated_at':large['updated_at']}).status_code==413


def test_saved_note_export_profile_reference_is_derived_and_not_a_write(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}","UPLOAD_FOLDER":str(tmp_path/'uploads')})
    c=app.test_client()
    source='---\ntitle: Fixture\nexportprofile: "server:Corporate"\n---\nBody'
    created=c.post('/api/notes',json={'title':'Fixture','content':source}).json
    assert created['export_profile']=='server:Corporate'
    assert created['content']==source
    path=f"/api/notes/{created['id']}"
    assert c.get(path).json==created
    updated=c.patch(path,json={'content':'Body','expected_updated_at':created['updated_at']}).json
    assert 'export_profile' not in updated
    assert updated['content']=='Body'
