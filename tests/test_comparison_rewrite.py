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
