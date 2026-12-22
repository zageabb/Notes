import {url} from './workspace.ts';

const limit=200000;
type Completion={value:string;references?:unknown;dictionary_references?:unknown;ste_evidence?:unknown};

// Network chunks are not necessarily complete lines or UTF-8 characters.
export async function readRewriteStream(body:ReadableStream<Uint8Array>,onDelta:(value:string)=>void,signal:AbortSignal):Promise<Completion>{
  const reader=body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true});
  let pending='',value='',wire=0;
  const stop=()=>{void reader.cancel().catch(()=>{})};
  signal.addEventListener('abort',stop,{once:true});
  try{
    while(!signal.aborted){
      const chunk=await reader.read();
      if(signal.aborted)throw new Error('Generation stopped.');
      if(chunk.done)break;
      wire+=chunk.value.byteLength;
      if(wire>16000000)throw new Error('AI response exceeded the generation limit.');
      pending+=decoder.decode(chunk.value,{stream:true});
      let index:number;
      while((index=pending.indexOf('\n'))>=0){
        const line=pending.slice(0,index);pending=pending.slice(index+1);
        if(!line.trim())continue;
        if(line.length>1250000)throw new Error('Invalid AI stream.');
        const event=JSON.parse(line);
        if(event?.type==='delta'&&typeof event.value==='string'){
          if(value.length+event.value.length>limit)throw new Error('AI response exceeded the generation limit.');
          value+=event.value;onDelta(value);
        }else if(event?.type==='done'&&typeof event.value==='string'&&event.value.trim()&&event.value.length<=limit){
          return {value:event.value,references:event.references,dictionary_references:event.dictionary_references,ste_evidence:event.ste_evidence};
        }else if(event?.type==='error'){
          throw new Error('AI generation did not complete.');
        }else throw new Error('Invalid AI stream.');
      }
      if(pending.length>1250000)throw new Error('Invalid AI stream.');
    }
    throw new Error(signal.aborted?'Generation stopped.':'AI stream ended before completion.');
  }finally{
    signal.removeEventListener('abort',stop);
    await reader.cancel().catch(()=>{});
    reader.releaseLock();
  }
}

export async function streamRewrite(data:object,onDelta:(value:string)=>void,signal:AbortSignal):Promise<Completion>{
  const response=await fetch(url('api/v3/ai/rewrite-stream'),{
    method:'POST',headers:{'Content-Type':'application/json','X-Notes-Request':'1'},body:JSON.stringify(data),signal
  });
  if(!response.ok){
    const result=await response.json().catch(()=>null);
    throw new Error(result?.error||'Rewrite request failed ('+response.status+').');
  }
  if(!response.body||!response.headers.get('Content-Type')?.includes('application/x-ndjson'))throw new Error('Streaming rewrite is unavailable.');
  return readRewriteStream(response.body,onDelta,signal);
}
