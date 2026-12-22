import test from 'node:test';
import assert from 'node:assert/strict';
import {readRewriteStream} from './rewriteStream.ts';
import {comparisonCheckpoint,restoreComparison,draftFor,type Note} from './workspace.ts';

const encode=(value:string)=>new TextEncoder().encode(value);
const line=(record:object)=>JSON.stringify(record)+'\n';
function chunks(values:Uint8Array[]){
  return new ReadableStream<Uint8Array>({start(controller){for(const value of values)controller.enqueue(value);controller.close()}});
}

test('rewrite streaming handles split UTF-8 and NDJSON, receives exact final value and references',async()=>{
  const bytes=encode(line({type:'delta',value:'A 🚀'})+line({type:'delta',value:'\r\nB'})+line({type:'done',value:'A 🚀\r\nB',references:[{citation:'fixture'}]}));
  const seen:string[]=[];
  const result=await readRewriteStream(chunks(Array.from(bytes,b=>Uint8Array.of(b))),v=>seen.push(v),new AbortController().signal);
  assert.deepEqual(seen,['A 🚀','A 🚀\r\nB']);
  assert.equal(result.value,'A 🚀\r\nB');
  assert.deepEqual(result.references,[{citation:'fixture'}]);
});
test('rewrite streaming rejects truncation, malformed events, explicit failure and oversize with no completed draft',async()=>{
  for(const tail of ['',line({type:'error',message:'private upstream message'}),line({type:'invalid'}),line({type:'delta',value:'x'.repeat(200001)}),line({type:'done',value:''})]){
    let partial='';
    await assert.rejects(readRewriteStream(chunks([encode(line({type:'delta',value:'partial'})+tail)]),v=>partial=v,new AbortController().signal));
    assert.equal(partial,'partial');
  }
});
test('stop cancels the open reader without accepting a partial draft',async()=>{
  const controller=new AbortController();let cancelled=false,received='';
  const body=new ReadableStream<Uint8Array>({start(c){c.enqueue(encode(line({type:'delta',value:'first'})))},cancel(){cancelled=true}});
  await assert.rejects(readRewriteStream(body,v=>{received=v;controller.abort()},controller.signal),/stopped/);
  assert.equal(received,'first');assert.equal(cancelled,true);
});
test('recovered partial draft stays incomplete',()=>{
  const note:Note={id:1,title:'A',content:'Original',updated_at:'v1',notebook_id:1,notebook:'Inbox',tags:[],deleted:false,archived:false,pinned:false,favourite:false,attachments:[]};
  const draft=draftFor(note),proposal={noteId:1,baseVersion:'v1',base:draft,kind:'content',value:'Partial',incomplete:true};
  const record=comparisonCheckpoint(proposal,note,draft,'owner',1234);
  assert.ok(record);assert.deepEqual(restoreComparison(JSON.stringify(record),note,'owner',1235),proposal);
});
