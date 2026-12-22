from test_dictionary import fixture
from notes_app.models import NoteRevision


def test_revision_bound_refinement_is_proposal_only(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client()
    n=c.post('/api/notes',json={'title':'Fixture','content':'Original'}).json
    calls=[]
    def generate(prompt,**kwargs):
        calls.append(prompt)
        return '# Revised'
    monkeypatch.setattr('notes_app.services.ollama_generate',generate)
    args={'note_id':n['id'],'skill':'rewrite','expected_updated_at':n['updated_at'],'instruction':'Shorten','draft_content':'Edited draft'}
    r=c.post('/api/ai/skill',json=args)
    assert r.status_code==200 and r.json['value']=='# Revised'
    assert 'Edited draft' in calls[0] and 'Original' in calls[0] and 'Shorten' in calls[0]
    assert c.get(f"/api/notes/{n['id']}").json['content']=='Original'
    with app.app_context():assert NoteRevision.query.count()==0
    for override,code in [({'draft_content':None},400),({'draft_content':'x'*18001},400),({'skill':'summarise'},409),({'expected_updated_at':'old'},409)]:
        assert c.post('/api/ai/skill',json=args|override).status_code==code
    assert len(calls)==1
    c.patch(f"/api/notes/{n['id']}",json={'content':'Later edit'})
    assert c.post('/api/ai/skill',json=args).status_code==409
    assert len(calls)==1


def test_approved_comparison_copy_preserves_source_and_tags(tmp_path):
    from io import BytesIO
    from notes_app.models import Note, Attachment
    app=fixture(tmp_path);c=app.test_client()
    notebook=c.post('/api/notebooks',json={'name':'Copy folder'}).json
    section=c.post('/api/v3/sections',json={'notebook_id':notebook['id'],'name':'Section'}).json
    original=c.post('/api/notes',json={'title':'Source','content':'Original','notebook_id':notebook['id'],'section_id':section['id'],'tags':['test']}).json
    aid=c.post(f"/api/notes/{original['id']}/attachments",data={'file':(BytesIO(b'fixture'),'source.txt')}).json['id']
    source=c.get(f"/api/notes/{original['id']}").json
    url=f"/api/v3/notes/{source['id']}/comparison-copy"
    args={'title':'Revised','content':f'New [file](attachments/{aid})','expected_updated_at':source['updated_at'],'confirm':True}
    for change,code in [({'confirm':False},400),({'expected_updated_at':'old'},409),({'title':' '},400),({'content':None},400),({'content':'x'*200001},400),({'notebook_id':999},400)]:
        assert c.post(url,json=args|change).status_code==code
    with app.app_context():assert Note.query.count()==1
    r=c.post(url,json=args)
    assert r.status_code==201,r.json
    copied=r.json
    assert copied['id']!=source['id'] and copied['content']==args['content'] and copied['tags']==source['tags']
    assert copied['notebook_id']==source['notebook_id'] and copied['section_id']==source['section_id'] and not copied['attachments']
    assert c.get(f"/api/notes/{source['id']}").json==source
    assert c.get(f"/attachments/{aid}").data==b'fixture'
    with app.app_context():assert Note.query.count()==2 and Attachment.query.count()==1


def test_copy_owner_scope_and_stale_source(tmp_path):
    from test_workspaces import config, HEADERS, URL
    from notes_app import create_app
    from notes_app.models import Note
    app=create_app(config(tmp_path));c=app.test_client()
    assert c.post(URL,json={'confirm':True},headers=HEADERS).status_code==201
    n=c.post('/api/notes',json={'title':'Source','content':'Original'},headers=HEADERS).json
    url=f"/api/v3/notes/{n['id']}/comparison-copy"
    args={'title':'Revised','content':'Copy','expected_updated_at':n['updated_at'],'confirm':True}
    assert c.post(url,json=args).status_code==401
    assert c.post(url,json=args,headers={**HEADERS,'X-UDA-User':'other@example.invalid'}).status_code==403
    assert c.post(url,json=args,headers={**HEADERS,'Origin':'https://wrong.example.invalid'}).status_code==403
    c.patch(f"/api/notes/{n['id']}",json={'content':'Later'},headers=HEADERS)
    assert c.post(url,json=args,headers=HEADERS).status_code==409
    refreshed=c.get(f"/api/notes/{n['id']}",headers=HEADERS).json
    assert c.post(url,json=args|{'expected_updated_at':refreshed['updated_at']},headers=HEADERS).status_code==201
    with app.app_context():assert Note.query.count()==2
