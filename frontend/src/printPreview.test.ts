import test from 'node:test';
import assert from 'node:assert/strict';
import {printSnapshotKey,previewPageInfo} from './printPreview.ts';
import {standardExportSettings} from './exportProfiles.ts';

test('print preview snapshot binds document identity, revision and exact settings',()=>{
  const s=standardExportSettings(),key=printSnapshotKey(4,'v1',s);
  assert.equal(key,printSnapshotKey(4,'v1',{...s}));
  assert.notEqual(key,printSnapshotKey(5,'v1',s));
  assert.notEqual(key,printSnapshotKey(4,'v2',s));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,cover:true}));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,accent:'234567'}));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,graphics:false}));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,coverStyle:'report'}));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,coverSubtitle:'Report'}));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,headerLogo:true}));
  assert.notEqual(key,printSnapshotKey(4,'v1',{...s,footerAlignment:'center'}));
});
test('preview response accepts only matching bounded PNG page metadata',()=>{
  const headers=(page:string,count:string,type='image/png')=>new Headers({'X-Notes-Page-Number':page,'X-Notes-Page-Count':count,'Content-Type':type});
  assert.deepEqual(previewPageInfo(headers('2','5'),2),{page:2,count:5});
  for(const [p,c,t] of [['1','5','image/png'],['2','1','image/png'],['2','201','image/png'],['2','5','text/html'],['2.0','5','image/png'],['2','5\n6','image/png']]){
    assert.throws(()=>previewPageInfo(headers(p,c,t),2));
  }
  assert.throws(()=>previewPageInfo(new Headers(),2));
});
