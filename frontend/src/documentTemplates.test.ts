import test from 'node:test';
import assert from 'node:assert/strict';
import {builtInTemplates,templateFields,instantiateTemplate,emptyTemplateLibrary,saveDocumentTemplate,deleteDocumentTemplate,readTemplateLibrary,writeDocumentTemplates,documentTemplateKey,templateLimit,templateSourceBytes} from './documentTemplates.ts';

test('all built-in Markdown structures generate valid literal placeholder replacements',()=>{
  for(const template of builtInTemplates){
    const values=Object.fromEntries(templateFields(template.source).map(field=>[field,field==='date'?'2026-12-24':field==='title'?'Panel report':'Fixture']));
    const result=instantiateTemplate(template.source,values);
    assert.equal(result.title,'Panel report');
    assert.match(result.content,/title: "Panel report"/);
    assert.ok(!result.content.includes('{{'));
    assert.ok(template.source.includes('{{title}}'));
  }
});
test('front matter is quoted, ordinary body literal, substitution non-recursive',()=>{
  const source='---\r\ntitle: {{title}}\r\nreference: {{reference}}\r\ndate: {{date}}\r\n---\r\n\r\n## {{title}}\n{{value}}';
  const values={title:'A: "B"',reference:'# identifier: part',date:'2026-12-24',value:'{{title}} $&'};
  const output=instantiateTemplate(source,values);
  assert.equal(output.content,'---\r\ntitle: "A: \\"B\\""\r\nreference: "# identifier: part"\r\ndate: "2026-12-24"\r\n---\r\n\r\n## A: "B"\n{{title}} $&');
  assert.throws(()=>instantiateTemplate(source,{...values,date:'2026-02-30'}),/dates/);
  assert.throws(()=>instantiateTemplate(source,{...values,reference:'line\n---'}),/single-line/);
  assert.throws(()=>instantiateTemplate(source,{...values,value:''}),/single-line/);
  assert.throws(()=>instantiateTemplate('---\ntitle: prefix {{title}}\n---\nbody',values),/entire field/);
  assert.throws(()=>instantiateTemplate('---\nunknown: {{title}}\n---\nbody',values),/Unsupported/);
});
test('custom template CRUD is bounded and does not modify built-ins',()=>{
  let lib=saveDocumentTemplate(emptyTemplateLibrary(),'Custom','## {{title}}');
  lib=saveDocumentTemplate(lib,'Renamed','## {{title}}\n{{reference}}','Custom');
  assert.deepEqual(readTemplateLibrary(JSON.stringify(lib)),lib);
  assert.equal(lib.templates[0].name,'Renamed');
  assert.throws(()=>saveDocumentTemplate(lib,'renamed','text'),/already exists/);
  assert.throws(()=>saveDocumentTemplate(lib,'Technical report','text'),/already exists/);
  assert.throws(()=>saveDocumentTemplate(lib,'Large','x'.repeat(templateSourceBytes+1)));
  assert.throws(()=>saveDocumentTemplate(lib,'Fields',Array.from({length:17},(_,i)=>'{{x'+i+'}}').join(' ')));
  assert.deepEqual(deleteDocumentTemplate(lib,'Renamed'),emptyTemplateLibrary());
  let full=emptyTemplateLibrary();
  for(let i=0;i<templateLimit;i++)full=saveDocumentTemplate(full,'Name '+i,'body');
  assert.throws(()=>saveDocumentTemplate(full,'Overflow','body'));
});
test('scope keys separate identities and writes reject stale or unavailable storage',()=>{
  const a=documentTemplateKey('/notes/','owner A')!,b=documentTemplateKey('/notes/','owner B')!;
  assert.notEqual(a,b);assert.notEqual(a,documentTemplateKey('/another/','owner A'));
  assert.equal(documentTemplateKey('/notes/',null),null);
  const items=new Map<string,string>(),storage={getItem:(k:string)=>items.get(k)??null,setItem:(k:string,v:string)=>{items.set(k,v)}};
  const lib=saveDocumentTemplate(emptyTemplateLibrary(),'Custom','body');
  const raw=writeDocumentTemplates(storage,a,null,lib);
  assert.deepEqual(readTemplateLibrary(raw),lib);
  assert.throws(()=>writeDocumentTemplates(storage,a,null,emptyTemplateLibrary()),/another tab/);
  assert.equal(storage.getItem(a),raw);assert.equal(storage.getItem(b),null);
  assert.throws(()=>writeDocumentTemplates({...storage,setItem:()=>{throw new Error('quota')}},a,raw,lib),/quota/);
});
