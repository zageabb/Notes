import test from 'node:test';
import assert from 'node:assert/strict';
import {buildTable, draftFor, proposalMatches, type Note} from './workspace.ts';
test('table generation creates header, separator and requested rows',()=>{
  assert.equal(buildTable(2,3).split('\n').length,4);
  assert.match(buildTable(1,2),/\| Column 1 \| Column 2 \|/);
  assert.throws(()=>buildTable(51,2));
  assert.throws(()=>buildTable(1,0));
});
test('AI proposal is bound to note identity, revision and exact draft',()=>{
  const note: Note={id:7,title:'A',content:'Original',updated_at:'1',notebook_id:1,notebook:'Inbox',tags:[],deleted:false,archived:false,pinned:false,favourite:false,attachments:[]};
  const draft=draftFor(note), proposal={noteId:7,baseVersion:'1',base:draft,kind:'content',value:'Revised'};
  assert.ok(proposalMatches(proposal,note,draft));
  assert.ok(!proposalMatches(proposal,{...note,id:8},draft));
  assert.ok(!proposalMatches(proposal,{...note,updated_at:'2'},draft));
  assert.ok(!proposalMatches(proposal,note,{...draft,content:'New edit'}));
});

import {normaliseLayout,groupedNotes,syncedScroll} from './workspace.ts';
test('layout settings are clamped, typed, deduplicated and never store document text',()=>{
  const p=normaliseLayout({navigationWidth:10000,assistantWidth:-1,split:95,mode:'bad',expanded:[1,1,2,-1,'3'],lastNote:7,sync:true,content:'private'});
  assert.equal(p.navigationWidth,460);
  assert.equal(p.assistantWidth,220);
  assert.equal(p.split,80);
  assert.equal(p.mode,'split');
  assert.deepEqual(p.expanded,[1,2]);
  assert.equal(p.lastNote,7);
  assert.equal(p.sync,true);
  assert.ok(!('content' in p));
  assert.equal(normaliseLayout(null).split,50);
});
test('documents group by stable notebook ID and retain unassigned or unknown notes',()=>{
  const groups=groupedNotes([{id:1,name:'A'},{id:2,name:'B'},{id:3,name:'Empty'}],[
    {id:4,title:'Z',notebook_id:1,updated_at:''},{id:2,title:'A',notebook_id:1,updated_at:''},
    {id:3,title:'Same',notebook_id:2,updated_at:''},{id:5,title:'Same',notebook_id:99,updated_at:''},
    {id:6,title:'Unassigned',notebook_id:null,updated_at:''}
  ]);
  assert.deepEqual(groups.get(1)?.map(n=>n.id),[2,4]);
  assert.deepEqual(groups.get(2)?.map(n=>n.id),[3]);
  assert.equal(groups.get(3)?.length,0);
  assert.equal(groups.get(null)?.length,2);
});
test('synchronised scroll uses bounded relative document position',()=>{
  assert.equal(syncedScroll(100,400,1000),250);
  assert.equal(syncedScroll(900,400,1000),1000);
  assert.equal(syncedScroll(20,0,300),0);
  assert.equal(syncedScroll(5,10,0),0);
});

import {validateMarkdownSelection,markdownImportLimits} from './workspace.ts';
test('Markdown selection enforces extension, count and byte limits',()=>{
  assert.equal(validateMarkdownSelection([{name:'A.MD',size:10},{name:'B.markdown',size:0}]),null);
  assert.ok(validateMarkdownSelection([]));
  assert.ok(validateMarkdownSelection([{name:'A.md.exe',size:1}]));
  assert.ok(validateMarkdownSelection([{name:'A.md',size:markdownImportLimits.fileBytes+1}]));
  assert.ok(validateMarkdownSelection(Array.from({length:26},()=>({name:'A.md',size:1}))));
  assert.ok(validateMarkdownSelection(Array.from({length:6},()=>({name:'A.md',size:markdownImportLimits.fileBytes}))));
  assert.equal(validateMarkdownSelection(Array.from({length:5},()=>({name:'A.md',size:markdownImportLimits.fileBytes}))),null);
});

import {api} from './workspace.ts';
test('API requests carry the same-origin marker including multipart imports', async (t)=>{
  const previous=Object.getOwnPropertyDescriptor(globalThis,'document');
  Object.defineProperty(globalThis,'document',{configurable:true,value:{baseURI:'https://notes.example.invalid/apps/notes/'}});
  t.after(()=>{
    if(previous)Object.defineProperty(globalThis,'document',previous);
    else Reflect.deleteProperty(globalThis,'document');
  });
  const requests: {url:string;init?:RequestInit}[]=[];
  t.mock.method(globalThis,'fetch',async (url:string,init?:RequestInit)=>{
    requests.push({url,init});return new Response('{}',{status:200});
  });
  await api('api/notes',{method:'POST',body:'{}'});
  const form=new FormData();form.set('notebook_id','');
  await api('api/v3/import/markdown',{method:'POST',body:form});
  assert.equal(requests[0].url,'https://notes.example.invalid/apps/notes/api/notes');
  for(const r of requests)assert.equal(new Headers(r.init?.headers).get('X-Notes-Request'),'1');
  assert.equal(new Headers(requests[0].init?.headers).get('Content-Type'),'application/json');
  assert.equal(new Headers(requests[1].init?.headers).has('Content-Type'),false);
});

import {sectionChildren,sectionOptions,sectionPath,type Section} from './workspace.ts';
test('recursive section paths and destination choices exclude self and descendants',()=>{
  const sections:Section[]=[
    {id:1,name:'Root',notebook_id:1,parent_id:null,position:1},
    {id:2,name:'Child',notebook_id:1,parent_id:1,position:0},
    {id:3,name:'Grandchild',notebook_id:1,parent_id:2,position:0},
    {id:4,name:'Sibling',notebook_id:1,parent_id:null,position:0},
    {id:5,name:'Other notebook',notebook_id:2,parent_id:null,position:0}
  ];
  assert.deepEqual(sectionPath(sections,3).map(s=>s.id),[1,2,3]);
  assert.deepEqual(sectionOptions(sections,1,1).map(s=>s.id),[4]);
  assert.deepEqual(sectionChildren(sections,1,null).map(s=>s.id),[4,1]);
  assert.equal(sectionOptions(sections,2,1)[0].id,5);
  assert.ok(sectionPath([{...sections[0],parent_id:1}],1).length===1);
});

import {findTables,newTable,tableMarkdown,insertTable,replaceTable} from './tables.ts';
test('table editor detects simple rows, alignments and inline Markdown without splitting code or escaped pipes',()=>{
  const src=['# Before','','|  Part  | Qty |','| :--- | ---: |','| **A** \\| B | `x|y` |','','# After'].join('\r\n');
  const [b]=findTables(src);
  assert.deepEqual(b.grid,{headers:['Part','Qty'],rows:[['**A** \\| B','`x|y`']],align:['left','right']});
  assert.equal(replaceTable(src,b,b.grid),src);
  const grid={...b.grid,rows:[['**A** \\| B','3'],['New','4']]};
  const result=replaceTable(src,b,grid);
  assert.equal(result.slice(0,b.start),src.slice(0,b.start));
  assert.ok(result.endsWith(src.slice(b.end)));
  assert.deepEqual(findTables(result)[0].grid,grid);
  assert.ok(!result.replaceAll('\r\n','').includes('\n'));
  assert.throws(()=>replaceTable(src.replace('Part','Different'),b,grid),/changed/);
});
test('table editor leaves unsupported regions and malformed tables untouched',()=>{
  const valid='| A | B |\n| --- | --- |\n| 1 | 2 |';
  for(const src of ['````text\n\n'+valid+'\n\n````','~~~\n\n'+valid+'\n\n~~~','---\n\n'+valid+'\n\n---','<div>\n\n'+valid+'\n\n</div>','> '+valid.replaceAll('\n','\n> '),'    '+valid.replaceAll('\n','\n    '),valid.replace('| 1 | 2 |','| 1 |'),valid.replace('| 1 | 2 |','| `unfinished | 2 |'),valid+'\nparagraph']){
    assert.deepEqual(findTables(src),[],src);
  }
  assert.equal(findTables('```text\n\n'+valid+'\n\n```\n\n'+valid).length,1);
  assert.equal(findTables(valid+'\n\n'+valid).length,2);
});
test('table editor validates single-line cell values and dimensions',()=>{
  const grid=newTable(1,2);
  assert.deepEqual(findTables(tableMarkdown(grid))[0].grid,grid);
  assert.throws(()=>newTable(51,2));
  assert.throws(()=>newTable(1,21));
  assert.throws(()=>tableMarkdown({...grid,rows:[['bad|pipe','']]}),/literal pipe/);
  assert.throws(()=>tableMarkdown({...grid,rows:[['multi\nline','']]}),/single-line/);
  assert.throws(()=>tableMarkdown({...grid,rows:[['bad']]}),/dimensions/);
  assert.doesNotThrow(()=>tableMarkdown({...grid,rows:[['good\\|pipe','`x|y`']]}));
});
test('table insertion preserves surrounding source and refuses selected text, split lines or fenced locations',()=>{
  const grid=newTable(1,2);
  const src='Before\n\nAfter';
  const inserted=insertTable(src,8,8,grid);
  assert.ok(inserted.startsWith('Before\n\n'));
  assert.ok(inserted.endsWith('\n\nAfter'));
  assert.equal(findTables(inserted).length,1);
  assert.throws(()=>insertTable(src,0,3,grid),/selecting text/);
  assert.throws(()=>insertTable(src,2,2,grid),/start or end/);
  assert.throws(()=>insertTable('```\n\n\n```',5,5,grid),/outside code/);
  assert.equal(findTables(insertTable('',0,0,grid)).length,1);
});
