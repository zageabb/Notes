import React,{useEffect,useMemo,useRef,useState} from 'react';
import {findTables,insertTable,newTable,replaceTable,type Alignment,type TableGrid} from './tables';

type Props={source:string;start:number;end:number;onApply:(content:string)=>void;onClose:()=>void};
export function TableEditor({source,start,end,onApply,onClose}:Props){
  const blocks=useMemo(()=>findTables(source),[source]);
  const [choice,setChoice]=useState(()=>blocks.findIndex(b=>start>=b.start&&start<=b.end));
  const [grid,setGrid]=useState<TableGrid>(()=>blocks[choice]?.grid??newTable());
  const [append,setAppend]=useState(false),[error,setError]=useState('');
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{dialog.current?.showModal()},[]);
  function select(value:number){setChoice(value);setGrid(blocks[value]?.grid??newTable());setError('')}
  function cell(row:number,col:number,value:string){setGrid(g=>row<0?{...g,headers:g.headers.map((v,i)=>i===col?value:v)}:{...g,rows:g.rows.map((r,i)=>i===row?r.map((v,j)=>j===col?value:v):r)})}
  function addColumn(){setGrid(g=>({...g,headers:[...g.headers,'Column '+(g.headers.length+1)],align:[...g.align,'none'],rows:g.rows.map(row=>[...row,''])}))}
  function removeColumn(i:number){setGrid(g=>({...g,headers:g.headers.filter((_,j)=>j!==i),align:g.align.filter((_,j)=>j!==i),rows:g.rows.map(row=>row.filter((_,j)=>j!==i))}))}
  function apply(){
    try{
      const next=choice>=0?replaceTable(source,blocks[choice],grid):insertTable(source,append?source.length:start,append?source.length:end,grid);
      onApply(next);
    }catch(e){setError(e instanceof Error?e.message:String(e))}
  }
  return <dialog className="import-dialog table-editor" ref={dialog} aria-label="Table editor" onCancel={e=>{e.preventDefault();onClose()}}>
    <h2>Table editor</h2>
    <label>Table<select aria-label="Table" value={choice} onChange={e=>select(Number(e.target.value))}><option value={-1}>Create new table</option>{blocks.map((block,i)=><option value={i} key={block.start}>Line {block.line}: {block.grid.headers.join(' / ').slice(0,100)}</option>)}</select></label>
    {choice<0&&<label className="workspace-confirm"><input type="checkbox" checked={append} onChange={e=>setAppend(e.target.checked)}/>Insert at end of document instead of cursor.</label>}
    <p className="import-hint">Edit Markdown directly in each cell. Use \| for a literal pipe outside inline code. Changes stay in the document draft until you save.</p>
    <div className="actions"><button type="button" disabled={grid.rows.length>=50} onClick={()=>setGrid(g=>({...g,rows:[...g.rows,Array(g.headers.length).fill('')]}))}>Add row</button><button type="button" disabled={grid.headers.length>=20} onClick={addColumn}>Add column</button></div>
    <div className="table-edit-scroll"><table className="table-edit-grid"><thead><tr><th scope="col">Row</th>{grid.headers.map((v,i)=><th scope="col" key={i}><input aria-label={'Header '+(i+1)} value={v} onChange={e=>cell(-1,i,e.target.value)}/><select aria-label={'Alignment '+(i+1)} value={grid.align[i]} onChange={e=>setGrid(g=>({...g,align:g.align.map((a,j)=>j===i?e.target.value as Alignment:a)}))}><option value="none">Default</option><option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option></select><button type="button" disabled={grid.headers.length<=1} aria-label={'Remove column '+(i+1)} onClick={()=>removeColumn(i)}>Remove</button></th>)}</tr></thead><tbody>{grid.rows.map((row,i)=><tr key={i}><th scope="row">{i+1}<button type="button" disabled={grid.rows.length<=1} aria-label={'Remove row '+(i+1)} onClick={()=>setGrid(g=>({...g,rows:g.rows.filter((_,j)=>j!==i)}))}>×</button></th>{row.map((v,j)=><td key={j}><input aria-label={'Row '+(i+1)+' column '+(j+1)} value={v} onChange={e=>cell(i,j,e.target.value)}/></td>)}</tr>)}</tbody></table></div>
    <p className="import-hint">{grid.rows.length} data rows · {grid.headers.length} columns. Only simple rectangular pipe tables can be edited here; other table formats remain in source.</p>
    {error&&<p role="alert" className="notice">{error}</p>}
    <div className="actions"><button type="button" className="primary" onClick={apply}>{choice>=0?'Apply table changes':'Insert table'}</button><button type="button" onClick={onClose}>Cancel</button></div>
  </dialog>
}
