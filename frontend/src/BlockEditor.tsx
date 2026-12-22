import React,{useEffect,useMemo,useRef,useState} from 'react';
import {blockTemplates,findBlocks,insertBlock,replaceBlock,blockDisplay,type BlockKind} from './blocks';

type Props={source:string;start:number;end:number;kind:BlockKind;onApply:(content:string)=>void;onClose:()=>void};
export function BlockEditor({source,start,end,kind,onApply,onClose}:Props){
  const blocks=useMemo(()=>findBlocks(source),[source]);
  const [choice,setChoice]=useState(()=>blocks.findIndex(b=>start>=b.start&&start<=b.end));
  const [language,setLanguage]=useState(blocks[choice]?.language??blockTemplates[kind].language);
  const [body,setBody]=useState(blocks[choice]?.body??blockTemplates[kind].body);
  const [append,setAppend]=useState(false),[error,setError]=useState('');
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{dialog.current?.showModal()},[]);
  function select(i:number){setChoice(i);setLanguage(blocks[i]?.language??blockTemplates[kind].language);setBody(blocks[i]?.body??blockTemplates[kind].body);setError('')}
  function apply(){
    try{onApply(choice>=0?replaceBlock(source,blocks[choice],language,body):insertBlock(source,append?source.length:start,append?source.length:end,language,body))}
    catch(e){setError(e instanceof Error?e.message:String(e))}
  }
  return <dialog className="import-dialog block-editor" ref={dialog} aria-label="Technical block editor" onCancel={e=>{e.preventDefault();onClose()}}>
    <h2>Technical block editor</h2>
    <label>Block<select aria-label="Block" value={choice} onChange={e=>select(Number(e.target.value))}><option value={-1}>Create new block</option>{blocks.map((b,i)=><option key={b.start} value={i}>Line {b.line}: {b.language||'Plain text'}</option>)}</select></label>
    {choice<0&&<label className="workspace-confirm"><input type="checkbox" checked={append} onChange={e=>setAppend(e.target.checked)}/>Insert at end of document instead of cursor.</label>}
    <label>Language<input list="technical-languages" value={language} onChange={e=>setLanguage(e.target.value)} placeholder="Plain text" maxLength={40}/></label>
    <datalist id="technical-languages">{['text','python','sql','javascript','typescript','bash','powershell','json','yaml','xml','html','css','c','cpp','csharp','java','mermaid','math','dot'].map(l=><option key={l} value={l}/>)}</datalist>
    <label>Block source<textarea rows={14} spellCheck={false} value={body} onChange={e=>setBody(e.target.value)}/></label>
    <p className="import-hint">{blockDisplay(language)==='math'?'Enter a KaTeX-compatible TeX equation without dollar delimiters.':blockDisplay(language)==='mermaid'?'Mermaid renders locally in the document preview.':blockDisplay(language)==='graphviz'?'Graphviz DOT is preserved as source; diagram rendering is not yet enabled.':'Code is displayed and highlighted, never executed.'}</p>
    {error&&<p role="alert" className="notice">{error}</p>}
    <div className="actions"><button type="button" className="primary" onClick={apply}>{choice>=0?'Apply block changes':'Insert block'}</button><button type="button" onClick={onClose}>Cancel</button></div>
  </dialog>
}
