import {test} from 'node:test';
import assert from 'node:assert/strict';
import {decodeServerDocumentTemplates} from './serverDocumentTemplates.ts';
import {emptyTemplateLibrary,saveDocumentTemplate} from './documentTemplates.ts';

test('private server document library response verifies revision and content independently of export profiles',()=>{
  const empty=emptyTemplateLibrary(),library=saveDocumentTemplate(empty,'Personal report','# {{title}}'),rev='a'.repeat(32);
  assert.deepEqual(decodeServerDocumentTemplates({revision:null,library:empty}),{revision:null,library:empty});
  assert.deepEqual(decodeServerDocumentTemplates({revision:rev,library}),{revision:rev,library});
  for(const value of [{revision:null,library},{revision:rev+'\n',library},{revision:'A'.repeat(32),library},{revision:rev,library:{version:5,profiles:[],defaultName:null}},{revision:rev,library,extra:true},{revision:rev,library:{version:1,templates:[{name:'Technical report',source:'test'}]}}])
    assert.throws(()=>decodeServerDocumentTemplates(value));
});
