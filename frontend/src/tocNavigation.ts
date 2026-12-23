// Only canonical, bounded server markers; never use them as selectors or URLs.
export function headingKey(raw:string|null):string|null {
  return raw!==null && /^[1-9][0-9]{0,2}$/.test(raw) && raw===String(Number(raw)) && Number(raw)<=200 ? raw : null;
}

export function bindTocNavigation(host:HTMLElement):void {
  const headings=new Map<string,HTMLElement|null>();
  for(const child of Array.from(host.children)){
    if(!/^H[1-6]$/.test(child.tagName))continue;
    const key=headingKey(child.getAttribute('data-notes-heading'));
    if(key!==null)headings.set(key,headings.has(key)?null:child as HTMLElement);
  }
  const toc=Array.from(host.children).find(child=>child.tagName==='DIV'&&child.className==='notes-generated-toc');
  if(!toc)return;
  for(const entry of toc.querySelectorAll<HTMLElement>('li > span.notes-toc-entry')){
    if(entry.childElementCount||entry.closest('pre,code')||!entry.textContent?.trim())continue;
    const key=headingKey(entry.getAttribute('data-notes-heading'));
    const target=key===null?null:headings.get(key);
    if(!target)continue;
    const button=document.createElement('button');
    button.type='button';
    button.className='notes-toc-link';
    button.textContent=entry.textContent;
    button.addEventListener('click',()=>{
      // No fragment URL, global lookup or document mutation. Existing
      // comparison sync-scroll rules still apply to resulting pane scroll.
      if(!host.contains(target))return;
      const pane=host.closest<HTMLElement>('.preview');
      if(pane){
        const top=target.getBoundingClientRect().top-pane.getBoundingClientRect().top+pane.scrollTop-12;
        pane.scrollTo({top,behavior:'auto'});
      }else target.scrollIntoView({block:'start',inline:'nearest'});
      target.tabIndex=-1;
      target.focus({preventScroll:true});
    });
    entry.replaceChildren(button);
  }
}
