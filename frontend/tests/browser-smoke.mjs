// Run only against the isolated fixture server created by scripts/test-v3-browser.sh.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import { chromium } from 'playwright-core';
const executablePath=process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
if(!executablePath)throw new Error('Set PLAYWRIGHT_CHROMIUM_EXECUTABLE to an installed Chromium/Chrome binary');
const origin=process.env.NOTES_TEST_URL;
if(!origin || !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin))throw new Error('Use an isolated loopback test server');
const browser=await chromium.launch({executablePath,headless:true,args:['--no-proxy-server',...(process.env.NOTES_TEST_CHROMIUM_NO_SANDBOX==='1'?['--no-sandbox']:[])]});
try {
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 // Seed synthetic documents only; never read or print existing note contents.
 const fixtures=await page.request.get(origin+'/api/notebooks');
 const inbox=(await fixtures.json()).find(n=>n.name==='Inbox');
 assert.ok(inbox);
 const second=await page.request.post(origin+'/api/notebooks',{data:{name:'Fixture second notebook'}});
 assert.ok(second.ok());
 const secondNotebook=await second.json();
 for(let i=0;i<35;i++){
   const created=await page.request.post(origin+'/api/notes',{data:{title:'Fixture title '+i,content:'Synthetic fixture',notebook_id:inbox.id}});
   assert.ok(created.ok());
 }
 assert.ok((await page.request.post(origin+'/api/notes',{data:{title:'Second notebook fixture',content:'Synthetic fixture',notebook_id:secondNotebook.id}})).ok());
 await page.goto(origin+'/v3');
 // Packaged knowledge is available before opening a document, without a model.
 await page.getByRole('button',{name:'Knowledge',exact:true}).click();
 const knowledge=page.getByRole('dialog',{name:'Knowledge library'});
 await knowledge.getByLabel('Search built-in references').fill('table');
 await knowledge.getByRole('button',{name:/^Tables/}).click();
 await knowledge.getByText('Rectangular pipe tables and alignment',{exact:true}).waitFor();
 await knowledge.getByRole('button',{name:'Show source'}).click();
 assert.match(await knowledge.locator('.knowledge-source').textContent(),/Component/);
 await knowledge.getByRole('button',{name:'Close',exact:true}).click();
 await page.getByRole('button',{name:/^Inbox/}).click();
 await page.getByRole('button',{name:'Fixture title 0',exact:true}).waitFor();
 await page.getByRole('button',{name:/^Fixture second notebook/}).click();
 await page.getByRole('button',{name:'Second notebook fixture',exact:true}).waitFor();
 assert.equal(await page.getByRole('button',{name:/^Inbox/}).getAttribute('aria-expanded'),'true');
 await page.getByRole('button',{name:/^Inbox/}).click();
 await page.getByRole('button',{name:'Fixture title 0',exact:true}).waitFor({state:'hidden'});
 await page.getByRole('button',{name:'New document',exact:true}).click();
 await page.getByRole('textbox',{name:'Document title'}).fill('Browser smoke');
 await page.getByRole('textbox',{name:'Markdown source'}).fill('# Inspection\n\n| Part | Qty |\n| --- | --- |\n| Relay | 2 |\n\n```python\nprint("ok")\n```\n\n```mermaid\nflowchart LR\n A[Start] --> B[Finish]\n```\n'+Array.from({length:100},(_,i)=>'## Section '+i+'\n\nSynthetic long document paragraph.\n\n').join(''));
 // Edit only the existing table, leaving surrounding Markdown untouched.
 const beforeTableEdit=await page.getByRole('textbox',{name:'Markdown source'}).inputValue();
 await page.getByRole('button',{name:'Insert',exact:true}).click();
 await page.getByRole('button',{name:'Table',exact:true}).click();
 const tableEditor=page.getByRole('dialog',{name:'Table editor'});
 await tableEditor.getByLabel('Table',{exact:true}).selectOption('0');
 await tableEditor.getByLabel('Row 1 column 2',{exact:true}).fill('3');
 await tableEditor.getByRole('button',{name:'Add row',exact:true}).click();
 await tableEditor.getByLabel('Row 2 column 1',{exact:true}).fill('Fuse');
 await tableEditor.getByLabel('Row 2 column 2',{exact:true}).fill('4');
 await tableEditor.getByRole('button',{name:'Apply table changes'}).click();
 assert.equal(await page.getByRole('textbox',{name:'Markdown source'}).inputValue(),beforeTableEdit.replace('| Relay | 2 |','| Relay | 3 |\n| Fuse | 4 |'));
 const beforeBlockEdit=await page.getByRole('textbox',{name:'Markdown source'}).inputValue();
 await page.getByRole('button',{name:'Code block',exact:true}).click();
 let blockEditor=page.getByRole('dialog',{name:'Technical block editor'});
 await blockEditor.getByLabel('Block',{exact:true}).selectOption('0');
 await blockEditor.getByLabel('Block source').fill('print("edited")');
 await blockEditor.getByRole('button',{name:'Apply block changes'}).click();
 assert.equal(await page.getByRole('textbox',{name:'Markdown source'}).inputValue(),beforeBlockEdit.replace('print("ok")','print("edited")'));
 await page.getByRole('button',{name:'Equation',exact:true}).click();
 blockEditor=page.getByRole('dialog',{name:'Technical block editor'});
 await blockEditor.getByLabel('Block',{exact:true}).selectOption('-1');
 await blockEditor.getByLabel('Insert at end of document instead of cursor.').check();
 await blockEditor.getByLabel('Block source').fill(String.raw`\frac{V}{I}=R`);
 await blockEditor.getByRole('button',{name:'Insert block',exact:true}).click();
 await page.locator('.preview .equation .katex-display').waitFor({timeout:30000});
 await page.getByRole('button',{name:'Graphviz source',exact:true}).click();
 blockEditor=page.getByRole('dialog',{name:'Technical block editor'});
 await blockEditor.getByLabel('Block',{exact:true}).selectOption('-1');
 await blockEditor.getByLabel('Insert at end of document instead of cursor.').check();
 await blockEditor.getByRole('button',{name:'Insert block',exact:true}).click();
 await page.getByText('Graphviz rendering is not available yet; DOT source retained.').waitFor({timeout:30000});
 await page.getByRole('button',{name:'Home',exact:true}).click();
 await page.getByRole('button',{name:'Save',exact:true}).click();
 await page.getByRole('status').getByText('Saved',{exact:true}).waitFor({timeout:10000});
 await page.getByRole('button',{name:'Review',exact:true}).click();
 await page.getByRole('button',{name:'Custom dictionary',exact:true}).click();
 const dictionary=page.getByRole('dialog',{name:'Custom dictionary'});
 await dictionary.getByLabel('Terminology type').selectOption('abbreviation');
 await dictionary.getByLabel('Term or abbreviation').fill('CT');
 await dictionary.getByLabel('Meaning or expansion').fill('Current transformer');
 await dictionary.getByLabel('Part of speech').selectOption('noun');
 await dictionary.getByLabel('I approve this custom terminology', {exact:false}).check();
 await dictionary.getByRole('button',{name:'Save entry',exact:true}).click();
 await dictionary.getByText('Approved custom terminology saved.').waitFor();
 await dictionary.getByRole('button',{name:/^CT/}).waitFor();
 await dictionary.getByLabel('Dictionary scope').selectOption('document');
 await dictionary.getByText('No terms in this scope.').waitFor();
 await dictionary.getByLabel('Term or abbreviation').fill('Fixture term');
 await dictionary.getByLabel('Meaning or expansion').fill('Fixture definition');
 await dictionary.getByRole('button',{name:'Save entry',exact:true}).click();
 await dictionary.getByText('Draft terminology saved.').waitFor();
 await dictionary.getByRole('button',{name:'Close',exact:true}).click();
 await page.getByRole('button',{name:'STE vocabulary check',exact:true}).click();
 const ste=page.getByRole('dialog',{name:'STE vocabulary review'});
 await ste.getByText('No reference loaded',{exact:true}).waitFor();
 await ste.getByText('Import an authorized reference',{exact:true}).click();
 const refPack={format:'notes-ste-reference-v1',issue:'Synthetic browser fixture',source:'Test only',entries:[{word:'Inspection',part_of_speech:'noun',status:'allowed',meaning:'Synthetic',forms:[],alternatives:[]},{word:'Relay',part_of_speech:'noun',status:'not_allowed',meaning:'Synthetic',forms:[],alternatives:['Example']}]};
 await ste.getByLabel('Reference JSON').setInputFiles({name:'fixture.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(refPack))});
 await ste.getByLabel('I am authorized to store and use this reference',{exact:false}).check();
 await ste.getByRole('button',{name:'Import reference',exact:true}).click();
 await ste.getByText('Synthetic browser fixture',{exact:true}).waitFor();
 await ste.getByRole('button',{name:'Check current document'}).click();
 await ste.getByRole('button',{name:'Listed as not allowed: 1',exact:true}).click();
 await ste.getByText('Alternatives: Example',{exact:true}).waitFor();
 await ste.getByRole('button',{name:/Line /}).click();
 const selected=await page.getByRole('textbox',{name:'Markdown source'}).evaluate(el=>el.value.slice(el.selectionStart,el.selectionEnd));
 assert.equal(selected,'Relay');
 await page.getByRole('button',{name:'split',exact:true}).click();

 await page.getByRole('button',{name:'Export',exact:true}).click();
 for (const [name,extension] of [['HTML','html'],['Word','docx'],['PDF','pdf']]) {
   const link=page.getByRole('link',{name:'Export '+name,exact:true});
   const href=await link.getAttribute('href');
   assert.ok(href?.endsWith('.'+extension));
   const download=await page.request.get(new URL(href,origin).href);
   assert.ok(download.ok(), 'Export '+extension+' failed: '+download.status());
   assert.match(download.headers()['content-disposition'],new RegExp('\\.'+extension));
 }
 await page.getByRole('button',{name:'Formatted export…',exact:true}).click();
 const exportDialog=page.getByRole('dialog',{name:'Formatted export'});
 await exportDialog.getByLabel('Export format').selectOption('html');
 await exportDialog.getByLabel('Page orientation').selectOption('landscape');
 const downloaded=page.waitForEvent('download');
 await exportDialog.getByRole('button',{name:'Download',exact:true}).click();
 const file=await downloaded;
 const html=await readFile(await file.path(),'utf8');
 assert.equal((html.match(/data:image\/png;base64,/g)||[]).length,2);
 assert.match(html,/size:a4 landscape/);
 assert.match(html,/graphviz source|dot source/);
 await exportDialog.getByText('Export ready. 2 rendered technical graphics.').waitFor();
 for(const [format,magic] of [['docx','PK'],['pdf','%PDF']]){
   await exportDialog.getByLabel('Export format').selectOption(format);
   await exportDialog.getByLabel('Document title in header').check();
   await exportDialog.getByLabel('Page numbers').check();
   const pending=page.waitForEvent('download');
   await exportDialog.getByRole('button',{name:'Download',exact:true}).click();
   const binary=await readFile(await (await pending).path());
   assert.equal(binary.subarray(0,magic.length).toString(),magic);
   await exportDialog.getByText('Export ready. 2 rendered technical graphics.').waitFor();
 }
 await exportDialog.getByRole('button',{name:'Close',exact:true}).click();
 await page.getByRole('button',{name:'Home',exact:true}).click();
 await page.locator('.preview table').waitFor({timeout:15000});
 await page.locator('.preview code.hljs').waitFor({timeout:20000});
 const svg=page.locator('.preview .diagram svg');
 await svg.waitFor({timeout:30000});
 const mermaidScript=await page.locator('script[src*="mermaid.min-"]').getAttribute('src');
 assert.ok(mermaidScript,'Expected locally bundled Mermaid script');
 assert.equal(new URL(mermaidScript,origin).origin,origin);
 const labels=await svg.textContent();
 assert.match(labels,/Start/);
 assert.match(labels,/Finish/);
 const positions=()=>page.evaluate(()=>({
   header:document.querySelector('.top').getBoundingClientRect().top,
   footer:document.querySelector('.workspace footer').getBoundingClientRect().bottom,
   documentHeight:document.documentElement.scrollHeight,
   viewport:window.innerHeight,
   windowY:window.scrollY,
   assistantForm:document.querySelector('.assistant form').getBoundingClientRect().bottom,
 }));
 const before=await positions();
 const source=page.getByRole('textbox',{name:'Markdown source'});
 const preview=page.getByRole('region',{name:'Document preview'});
 await page.waitForFunction(()=>document.querySelector('.source').scrollHeight>document.querySelector('.source').clientHeight&&document.querySelector('.preview').scrollHeight>document.querySelector('.preview').clientHeight);
 await preview.evaluate(el=>{el.scrollTop=0});
 await source.evaluate(el=>{el.scrollTop=(el.scrollHeight-el.clientHeight)*.5});
 assert.ok(await source.evaluate(el=>el.scrollTop)>0);
 assert.equal(await preview.evaluate(el=>el.scrollTop),0);
 assert.deepEqual(await positions(),before);
 assert.ok(before.documentHeight<=before.viewport+1);
 await page.getByRole('button',{name:'Sync scroll'}).click();
 await source.evaluate(el=>{el.scrollTop=(el.scrollHeight-el.clientHeight)*.75});
 await page.waitForFunction(()=>{const e=document.querySelector('.preview');return e.scrollTop/(e.scrollHeight-e.clientHeight)>.70});
 await page.getByRole('button',{name:'Sync scroll'}).click();
 const nav=page.getByRole('complementary',{name:'Document navigation'});
 await nav.evaluate(el=>{el.scrollTop=el.scrollHeight});
 assert.ok(await nav.evaluate(el=>el.scrollTop)>0);
 assert.deepEqual(await positions(),before);
 const grip=page.getByRole('separator',{name:'Resize navigation'});
 const navWidth=await nav.evaluate(el=>el.getBoundingClientRect().width);
 await grip.press('ArrowRight');
 assert.ok(await nav.evaluate(el=>el.getBoundingClientRect().width)>navWidth);
 const splitGrip=page.getByRole('separator',{name:'Resize source and preview'});
 await splitGrip.press('ArrowRight');
 assert.equal(await splitGrip.getAttribute('aria-valuenow'),'55');
 // Exercise the assistant with a synthetic response, not an actual model.
 await page.getByLabel('Include matching approved custom terminology').check();
 await page.getByLabel('Include current document vocabulary findings in AI request').check();
 await page.route('**/api/ai/chat',route=>{
   assert.equal(route.request().postDataJSON().include_dictionary,true);
   assert.equal(route.request().postDataJSON().include_ste,true);
   return route.fulfill({json:{answer:'Synthetic response\n'.repeat(200),dictionary_references:[{id:1,version:1,term:'CT',scope:'library'}],ste_evidence:{reference:{issue:'Synthetic browser fixture'},counts:{listed_allowed:1},source_digest:'synthetic'}}});
 });
 await page.getByRole('textbox',{name:'Ask AI'}).fill('Synthetic question');
 await page.getByRole('button',{name:'Send',exact:true}).click();
 await page.getByText('Synthetic response',{exact:false}).waitFor();
 await page.getByText('CT · v1 · library',{exact:true}).waitFor();
 await page.getByText('Vocabulary evidence supplied (not compliance)',{exact:true}).waitFor();
 const assistantScroll=page.locator('.assistant-scroll');
 await assistantScroll.evaluate(el=>{el.scrollTop=el.scrollHeight});
 assert.ok(await assistantScroll.evaluate(el=>el.scrollTop)>0);
 assert.equal((await positions()).assistantForm,before.assistantForm);
 await page.reload();
 await page.getByRole('textbox',{name:'Document title'}).waitFor();
 assert.equal(await page.getByRole('textbox',{name:'Document title'}).inputValue(),'Browser smoke');
 assert.equal(await page.getByRole('separator',{name:'Resize source and preview'}).getAttribute('aria-valuenow'),'55');
 const search=page.getByRole('textbox',{name:'Search workspace'});
 await search.fill('Second notebook fixture');
 const filtered=page.getByRole('region',{name:'Filtered documents'});
 await filtered.getByRole('button',{name:/^Second notebook fixture/}).waitFor();
 await search.fill('');
 await page.setViewportSize({width:620,height:820});
 await page.getByRole('button',{name:'Toggle navigation'}).click();
 await page.getByRole('complementary',{name:'Document navigation'}).waitFor();
 await page.getByRole('button',{name:'Browser smoke',exact:true}).click();
 await page.getByRole('complementary',{name:'Document navigation'}).waitFor({state:'hidden'});
 await page.setViewportSize({width:1440,height:900});

 // Import Markdown as editable documents while retaining an unsaved draft.
 const sourceBeforeImport=await page.getByRole('textbox',{name:'Markdown source'}).inputValue();
 await page.getByRole('textbox',{name:'Markdown source'}).fill(sourceBeforeImport+'\nUnsaved fixture edit');
 await page.getByRole('button',{name:'Import Markdown',exact:true}).click();
 const importer=page.getByRole('dialog',{name:'Import Markdown documents'});
 await importer.getByLabel('Markdown files').setInputFiles({name:'Rejected.txt',mimeType:'text/plain',buffer:Buffer.from('Rejected fixture')});
 assert.equal(await importer.getByRole('button',{name:'Import 1 document',exact:true}).isDisabled(),true);
 await importer.getByRole('button',{name:'Cancel',exact:true}).click();
 await importer.waitFor({state:'hidden'});
 await page.getByRole('button',{name:'Import Markdown',exact:true}).click();
 await importer.getByLabel('Import destination notebook').selectOption(String(secondNotebook.id));
 const importedSource='# Imported document\n\n| Part | Qty |\n| --- | --- |\n| Relay | 3 |\n';
 await importer.getByLabel('Markdown files').setInputFiles([
   {name:'Browser import A.md',mimeType:'text/markdown',buffer:Buffer.from(importedSource)},
   {name:'Browser import B.markdown',mimeType:'text/markdown',buffer:Buffer.from('# Another imported fixture\n')}
 ]);
 await importer.getByRole('button',{name:'Import 2 documents',exact:true}).click();
 await importer.waitFor({state:'hidden'});
 await page.getByRole('status').getByText('Imported 2 documents into Fixture second notebook',{exact:true}).waitFor();
 assert.equal(await page.getByRole('textbox',{name:'Markdown source'}).inputValue(),sourceBeforeImport+'\nUnsaved fixture edit');
 await page.getByRole('textbox',{name:'Markdown source'}).fill(sourceBeforeImport);
 await page.getByRole('button',{name:'Browser import A',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('input[aria-label="Document title"]')?.value==='Browser import A');
 assert.equal(await page.getByRole('textbox',{name:'Document title'}).inputValue(),'Browser import A');
 assert.equal(await page.getByRole('textbox',{name:'Markdown source'}).inputValue(),importedSource);
 await page.getByRole('region',{name:'Document preview'}).locator('table').waitFor();
 await page.getByRole('button',{name:'Browser import B',exact:true}).waitFor();
 await page.getByRole('button',{name:'Browser smoke',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('input[aria-label="Document title"]')?.value==='Browser smoke');

 // Nested section operations using synthetic documents, independent of production data.
 const navRoot=page.getByRole('complementary',{name:'Document navigation'});
 await navRoot.getByRole('button',{name:'Notebook actions Fixture second notebook'}).click();
 page.once('dialog',d=>d.accept('Browser parent section'));
 await page.getByRole('dialog',{name:'Notebook actions'}).getByRole('button',{name:'New section'}).click();
 await navRoot.getByRole('button',{name:'Section actions Browser parent section'}).waitFor();
 await navRoot.getByRole('button',{name:'Section actions Browser parent section'}).click();
 page.once('dialog',d=>d.accept('Browser child section'));
 await page.getByRole('dialog',{name:'Section actions'}).getByRole('button',{name:'New subsection'}).click();
 await navRoot.getByRole('button',{name:'Section actions Browser child section'}).waitFor();
 await navRoot.getByRole('button',{name:'Document actions Browser import B'}).click();
 await page.getByRole('dialog',{name:'Document actions'}).getByRole('button',{name:'Move to…'}).click();
 let mover=page.getByRole('dialog',{name:'Move to'});
 await mover.getByLabel('Destination section').selectOption({label:'Browser parent section / Browser child section'});
 await mover.getByRole('button',{name:'Move',exact:true}).click();
 await mover.waitFor({state:'hidden'});
 await navRoot.getByRole('button',{name:'Section actions Browser parent section'}).click();
 await page.getByRole('dialog',{name:'Section actions'}).getByRole('button',{name:'Move to…'}).click();
 mover=page.getByRole('dialog',{name:'Move to'});
 await mover.getByLabel('Destination notebook').selectOption(String(inbox.id));
 await mover.getByLabel('Destination section').selectOption('');
 await mover.getByRole('button',{name:'Move',exact:true}).click();
 await mover.waitFor({state:'hidden'});
 await navRoot.getByRole('button',{name:'Section actions Browser parent section'}).waitFor();
 await navRoot.getByRole('button',{name:'Section actions Browser parent section'}).click();
 page.once('dialog',d=>d.accept('Renamed browser section'));
 await page.getByRole('dialog',{name:'Section actions'}).getByRole('button',{name:'Rename'}).click();
 await navRoot.getByRole('button',{name:'Section actions Renamed browser section'}).waitFor();
 await navRoot.getByRole('button',{name:'Document actions Browser import B'}).click();
 page.once('dialog',d=>d.accept('Renamed browser document'));
 await page.getByRole('dialog',{name:'Document actions'}).getByRole('button',{name:'Rename'}).click();
 await navRoot.getByRole('button',{name:'Renamed browser document',exact:true}).waitFor();

 if(process.env.NOTES_TEST_SCREENSHOT)await page.screenshot({path:process.env.NOTES_TEST_SCREENSHOT,fullPage:true});
 await page.getByRole('link',{name:'Notes v2'}).click();
 await page.locator('#appShell').waitFor();
 await page.goto(origin+'/v3');
 await page.getByRole('button',{name:'Browser smoke',exact:true}).click();
 await page.getByRole('textbox',{name:'Document title'}).waitFor();
 assert.equal(await page.getByRole('textbox',{name:'Document title'}).inputValue(),'Browser smoke');
 assert.deepEqual(errors,[]);
 console.log('PASS browser STE vocabulary review, dictionary management, Knowledge, technical blocks, formatted exports, notebook tree, viewport scrolling, sync scroll, sizing, preferences, search, mobile navigation, synthetic assistant, atomic Markdown import and unsaved draft preservation, create/save/reopen, Markdown render, v2 fallback');
} finally {await browser.close()}
