import test from 'node:test';
import assert from 'node:assert/strict';
import {emptyProfiles,standardExportSettings,saveProfile,deleteProfile,setDefaultProfile,
  decodeLibrary,validateLibrary,importProfiles,profileStorageKey,writeProfiles,profileLimit,profileBytes} from './exportProfiles.ts';

test('save, rename, update, default and delete preserve explicit export settings',()=>{
  const settings={...standardExportSettings(),profile:'corporate',brand:'ACME',footer:'Draft',cover:true};
  let library=saveProfile(emptyProfiles(),'Corporate A4',settings);
  library=setDefaultProfile(library,'Corporate A4');
  library=saveProfile(library,'Corporate Letter',{...settings,paper:'letter'},'Corporate A4');
  assert.equal(library.defaultName,'Corporate Letter');
  assert.equal(library.profiles[0].settings.paper,'letter');
  assert.deepEqual(decodeLibrary(JSON.stringify(library)),library);
  assert.throws(()=>saveProfile(library,'corporate letter',settings),/already exists/);
  assert.deepEqual(deleteProfile(library,'Corporate Letter'),emptyProfiles());
});

test('strict validation rejects unknown keys, unsafe options and invalid defaults',()=>{
  const settings=standardExportSettings();
  for(const invalid of [{...settings,documentId:1},{...settings,brand:'bad\n'}, {...settings,cover:1},
     {...settings,profile:'../../template'}, {...settings,margin:0},{...settings,footer:'x'.repeat(61)}]){
    assert.throws(()=>saveProfile(emptyProfiles(),'Test',invalid as typeof settings));
  }
  assert.throws(()=>validateLibrary({...emptyProfiles(),defaultName:'missing'}));
  assert.throws(()=>validateLibrary({...emptyProfiles(),version:6}));
  assert.throws(()=>decodeLibrary(' '.repeat(profileBytes+1)));
  assert.throws(()=>saveProfile(emptyProfiles(),'  ',settings));
});

test('import is atomic, case-insensitive, capped and never activates incoming default',()=>{
  const settings=standardExportSettings();
  const a=setDefaultProfile(saveProfile(emptyProfiles(),'A',settings),'A');
  const b=setDefaultProfile(saveProfile(emptyProfiles(),'B',settings),'B');
  assert.equal(importProfiles(a,b).defaultName,'A');
  assert.equal(importProfiles(emptyProfiles(),b).defaultName,null);
  assert.throws(()=>importProfiles(a,saveProfile(emptyProfiles(),'a',settings)));
  let full=emptyProfiles();
  for(let i=0;i<profileLimit;i++)full=saveProfile(full,'Profile '+i,settings);
  assert.throws(()=>importProfiles(full,b));
  assert.throws(()=>saveProfile(full,'Overflow',settings));
  assert.equal(a.profiles.length,1);
});

test('storage separates path and identity and refuses stale or failed writes',()=>{
  const a=profileStorageKey('/apps/notes/','owner A')!;
  const b=profileStorageKey('/apps/notes/','owner B')!;
  assert.notEqual(a,b);
  assert.notEqual(a,profileStorageKey('/notes/','owner A'));
  assert.equal(profileStorageKey('/apps/notes/',null),null);
  const values=new Map<string,string>();
  const storage={getItem:(k:string)=>values.get(k)??null,setItem:(k:string,v:string)=>{values.set(k,v)}};
  const library=saveProfile(emptyProfiles(),'A',standardExportSettings());
  const raw=writeProfiles(storage,a,null,library);
  assert.deepEqual(decodeLibrary(values.get(a)!),library);
  assert.throws(()=>writeProfiles(storage,a,null,emptyProfiles()),/another tab/);
  assert.equal(values.get(a),raw);assert.equal(storage.getItem(b),null);
  const broken={...storage,setItem:()=>{throw new Error('Quota exceeded')}};
  assert.throws(()=>writeProfiles(broken,a,raw,emptyProfiles()),/Quota/);
});

test('version 1, 2 and 3 profiles migrate losslessly to version 5 defaults',()=>{
  const {accent,tableTint,font,bodySize,coverAlignment,coverDetails,logo,coverStyle,coverSubtitle,headerLogo,headerDetails,headerAlignment,footerAlignment,hideCoverChrome,...legacy}=standardExportSettings();
  const saved=decodeLibrary(JSON.stringify({version:1,profiles:[{name:'Old',settings:{...legacy,brand:'ACME',profile:'corporate'}}],defaultName:'Old'}));
  assert.equal(saved.version,5);assert.equal(saved.defaultName,'Old');
  assert.deepEqual(saved.profiles[0].settings,{...standardExportSettings(),brand:'ACME',profile:'corporate'});
  const custom={...standardExportSettings(),accent:'174d55',tableTint:'eeeeee',font:'serif',bodySize:13,coverAlignment:'center'};
  const prior={...legacy,accent:'174D55',tableTint:'EEEEEE',font:'serif',bodySize:13,coverAlignment:'center'};
  const migrated=decodeLibrary(JSON.stringify({version:2,profiles:[{name:'V2',settings:prior}],defaultName:'V2'}));
  assert.equal(migrated.version,5);
  assert.deepEqual(migrated.profiles[0].settings,{...standardExportSettings(),...prior});
  const newer=saveProfile(saved,'New',custom);
  assert.equal(newer.profiles[1].settings.accent,'174D55');
  assert.equal(newer.profiles[1].settings.font,'serif');
  assert.deepEqual(decodeLibrary(JSON.stringify(newer)),newer);
  for(const invalid of [{...custom,accent:'FFFFFF'},{...custom,tableTint:'000000'},{...custom,accent:'123456\n'},{...custom,font:'url(remote)'},{...custom,bodySize:15},{...custom,coverAlignment:'right'}]){
    assert.throws(()=>saveProfile(saved,'Bad',invalid));
  }
});

test('branding profiles preserve cover summary and an explicitly included raster across portable JSON',()=>{
  const logo={base64:'iVBORw0KGgoB',mime:'image/png'};
  const settings={...standardExportSettings(),cover:true,coverDetails:true,logo};
  const library=setDefaultProfile(saveProfile(emptyProfiles(),'Corporate',settings),'Corporate');
  const restored=decodeLibrary(JSON.stringify(library));
  assert.deepEqual(restored,library);
  assert.deepEqual(restored.profiles[0].settings.logo,logo);
  assert.equal(restored.profiles[0].settings.coverDetails,true);
  const removed=saveProfile(restored,'Corporate',{...settings,logo:null},'Corporate');
  assert.equal(removed.profiles[0].settings.logo,null);
  assert.equal(library.profiles[0].settings.logo?.base64,logo.base64);
  assert.equal(importProfiles(emptyProfiles(),restored).defaultName,null);
  for(const bad of [{...logo,mime:'image/svg+xml'},{...logo,base64:'https://example.invalid/logo.png'},
    {...logo,base64:logo.base64+' '},{...logo,extra:'path'}, {base64:'PHN2Zy8+',mime:'image/png'}]){
    assert.throws(()=>saveProfile(emptyProfiles(),'Bad',{...settings,logo:bad}));
  }
});

test('aggregate branding cap rejects saves and imports atomically',()=>{
  const bytes=new Uint8Array(1024*1024);
  bytes.set([137,80,78,71,13,10,26,10]);
  let binary='';
  for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  const settings={...standardExportSettings(),logo:{base64:btoa(binary),mime:'image/png'}};
  const library=saveProfile(emptyProfiles(),'A',settings);
  assert.throws(()=>saveProfile(library,'B',settings),/2 MiB/);
  assert.throws(()=>importProfiles(library,saveProfile(emptyProfiles(),'B',settings)),/2 MiB/);
  assert.equal(library.profiles.length,1);
});

test('cover layouts and subtitle migrate and round trip without changing document data',()=>{
  const logo={base64:'iVBORw0KGgoB',mime:'image/png'};
  const {coverStyle,coverSubtitle,headerLogo,headerDetails,headerAlignment,footerAlignment,hideCoverChrome,...prior}=standardExportSettings();
  const v3=decodeLibrary(JSON.stringify({version:3,profiles:[{name:'Brand',settings:{...prior,logo,coverDetails:true}}],defaultName:'Brand'}));
  assert.equal(v3.version,5);
  assert.deepEqual(v3.profiles[0].settings,{...standardExportSettings(),...prior,logo,coverDetails:true});
  const settings={...v3.profiles[0].settings,cover:true,coverStyle:'report',coverSubtitle:'Engineering specification'};
  const library=saveProfile(v3,'Report',settings);
  assert.deepEqual(decodeLibrary(JSON.stringify(library)),library);
  for(const invalid of [{...settings,coverStyle:'custom CSS'},{...settings,coverSubtitle:'a\nb'},{...settings,coverSubtitle:'x'.repeat(61)}]){
    assert.throws(()=>saveProfile(v3,'Bad',invalid));
  }
});

test('version 4 profile migration preserves logo and cover; running chrome is validated and reusable',()=>{
  const {headerLogo,headerDetails,headerAlignment,footerAlignment,hideCoverChrome,...prior}=standardExportSettings();
  const logo={base64:'iVBORw0KGgoB',mime:'image/png'};
  const migrated=decodeLibrary(JSON.stringify({version:4,profiles:[{name:'Report',settings:{...prior,cover:true,logo,coverStyle:'report'}}],defaultName:'Report'}));
  assert.equal(migrated.version,5);
  assert.deepEqual(migrated.profiles[0].settings,{...standardExportSettings(),...prior,cover:true,logo,coverStyle:'report'});
  const settings={...migrated.profiles[0].settings,headerLogo:true,headerDetails:true,headerAlignment:'right',footerAlignment:'center',hideCoverChrome:true};
  const library=saveProfile(migrated,'Report',settings,'Report');
  assert.deepEqual(decodeLibrary(JSON.stringify(library)),library);
  for(const invalid of [{...settings,headerLogo:1},{...settings,headerDetails:'yes'},{...settings,headerAlignment:'justify'},{...settings,footerAlignment:'left'},{...settings,hideCoverChrome:null}]){
    assert.throws(()=>saveProfile(migrated,'Bad',invalid as typeof settings));
  }
});
