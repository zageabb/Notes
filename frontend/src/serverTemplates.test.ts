import test from 'node:test';
import assert from 'node:assert/strict';
import {decodeServerTemplates} from './serverTemplates.ts';
import {emptyProfiles,saveProfile,standardExportSettings,importProfiles} from './exportProfiles.ts';

test('server templates require a valid revision and separate validated library',()=>{
  const library=saveProfile(emptyProfiles(),'Engineering',{...standardExportSettings(),headerDetails:true});
  assert.deepEqual(decodeServerTemplates({revision:'a'.repeat(32),library}),{revision:'a'.repeat(32),library});
  assert.deepEqual(decodeServerTemplates({revision:null,library:emptyProfiles()}),{revision:null,library:emptyProfiles()});
  for(const invalid of [{revision:null,library},{revision:'no',library},{revision:'a'.repeat(32),library,owner:'other'},
    {revision:'a'.repeat(32),library:{...library,defaultName:'missing'}}])assert.throws(()=>decodeServerTemplates(invalid));
  assert.throws(()=>importProfiles(library,library));
});
