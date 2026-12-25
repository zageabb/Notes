import test from 'node:test';
import assert from 'node:assert/strict';
import {parseProfileReference,resolveProfileReference,setTemplateExportReference,templateExportReference} from './templateExportProfile.ts';
import {emptyProfiles,saveProfile,standardExportSettings} from './exportProfiles.ts';
import {instantiateTemplate,builtInTemplates,saveDocumentTemplate,emptyTemplateLibrary} from './documentTemplates.ts';

test('profile reference stays in template source and generated document without changing body or field values',()=>{
  const source='---\r\ntitle: {{title}}\r\nauthor: {{author}}\r\n---\r\n\r\n# Body\r\n';
  const linked=setTemplateExportReference(source,'server:Report "A"');
  assert.match(linked,/exportprofile: "server:Report \\"A\\""/);
  assert.equal(templateExportReference(linked),'server:Report "A"');
  assert.equal(setTemplateExportReference(linked,''),source);
  assert.equal(templateExportReference(setTemplateExportReference(linked,'browser:Corporate')),'browser:Corporate');
  const generated=instantiateTemplate(linked,{title:'Test',author:'Fixture'});
  assert.equal(templateExportReference(generated.content,false),'server:Report "A"');
  assert.ok(generated.content.endsWith('\r\n\r\n# Body\r\n'));
  assert.equal(saveDocumentTemplate(emptyTemplateLibrary(),'Custom',linked).templates[0].source,linked);
  const plain='## Body\n';
  assert.equal(setTemplateExportReference(setTemplateExportReference(plain,'browser:Report'),''),plain);
  assert.equal(templateExportReference(builtInTemplates[0].source),'');
});
test('references resolve exact named profile in explicitly selected scope only',()=>{
  const browser=saveProfile(emptyProfiles(),'Report',{...standardExportSettings(),paper:'letter'});
  const server=saveProfile(emptyProfiles(),'Report',{...standardExportSettings(),paper:'a4',orientation:'landscape'});
  assert.equal(resolveProfileReference('browser:Report',browser,server)?.settings.paper,'letter');
  assert.equal(resolveProfileReference('server:Report',browser,server)?.settings.orientation,'landscape');
  assert.equal(resolveProfileReference('server:Report',browser,null),null);
  assert.equal(resolveProfileReference('browser:report',browser,server),null);
  for(const value of ['other:Report','server:','browser: name','server:x\n','server:{{title}}','server:'+'x'.repeat(61)])assert.equal(parseProfileReference(value),null);
});
test('unsupported or duplicate front matter is not silently replaced',()=>{
  for(const source of ['---\nunknown: value\n---\nbody','---\ntitle: A\ntitle: B\n---\n','---\nnot closed','---\nexportprofile: server:A\nexportprofile: browser:B\n---\n'])assert.throws(()=>setTemplateExportReference(source,'server:Report'));
  assert.throws(()=>setTemplateExportReference('body','server:{{name}}'));
  assert.equal(templateExportReference('some text\n---\nexportprofile: server:A\n---'),'');
});
