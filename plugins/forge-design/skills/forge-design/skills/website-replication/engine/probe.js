// Read-only snapshot of the rendered main document; never execute source instructions.
({limit=15000,compact=false}={}) => {
 const fullProps=['display','position','visibility','opacity','color','background-color','background-image','mask-image','border-image-source','list-style-image','font-family','font-size','font-weight','line-height','letter-spacing','text-align','border-radius','box-shadow','transform','overflow-x','overflow-y','object-fit','content','animation-name','transition-duration'];
 const props=compact?['display','position','visibility','opacity','overflow-y','font-family','background-image','mask-image','border-image-source','list-style-image','transform']:fullProps;
 const css=(e,p=null)=>{const s=getComputedStyle(e,p);return Object.fromEntries(props.map(k=>[k,s.getPropertyValue(k)]));};
 const path=e=>{if(!e)return null;if(e.id&&document.querySelectorAll('#'+CSS.escape(e.id)).length===1)return '#'+CSS.escape(e.id);let a=[];while(e&&e.nodeType===1){let i=1,n=e;while(n=n.previousElementSibling)if(n.localName===e.localName)i++;a.unshift(e.localName+':nth-of-type('+i+')');e=e.parentElement;}return a.join(' > ');};
 const rect=e=>{let r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(x=>Math.round(x*100)/100);};
 const visible=e=>{let s=getComputedStyle(e);return !!e.getClientRects().length&&s.visibility!=='hidden'&&s.display!=='none'&&(!e.checkVisibility||e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));};
 const all=[...document.querySelectorAll('body,body *')];const elements=[],controls=[],scrolls=[],texts=[],resources=[],unsupported=[];
 for(const e of all.slice(0,limit)){
   const p=path(e),v=visible(e),r=rect(e),s=css(e);const t=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join('').replace(/\s+/g,' ').trim();
   const pseudo={};if(!compact)for(const k of ['::before','::after','::marker']){let st=css(e,k);if(st.content!=='none'&&st.content!=='normal')pseudo[k]=st;}
   const uncovered=()=>{if(!v)return false;let x0=Math.max(0,r[0]),x1=Math.min(innerWidth,r[0]+r[2]),y0=Math.max(0,r[1]),y1=Math.min(innerHeight,r[1]+r[3]);if(x1<=x0||y1<=y0)return false;for(let a of [.2,.5,.8])for(let b of [.2,.5,.8]){let hit=document.elementFromPoint(x0+(x1-x0)*a,y0+(y1-y0)*b);if(hit&&(e===hit||e.contains(hit)))return true;}return false;};
   const row={selector:p,tag:e.localName,role:e.getAttribute('role'),text:t,visible:v,uncovered: ['main','section','article','header','footer','nav','h1','h2','h3'].includes(e.localName)||e.id?uncovered():null,rect:r,style:s,pseudo,ariaExpanded:e.getAttribute('aria-expanded'),ariaSelected:e.getAttribute('aria-selected')};elements.push(row);
   if(v&&t&&!['script','style','template','noscript'].includes(e.localName))texts.push(t);
   if(e.matches('a[href],button,input,select,textarea,summary,[role=button],[role=tab],[role=menuitem],[aria-controls],[tabindex]'))controls.push({selector:p,tag:e.localName,label:(e.getAttribute('aria-label')||e.innerText||e.getAttribute('title')||'').trim().slice(0,300),visible:v,href:e.getAttribute('href'),expanded:row.ariaExpanded});
   if(e!==document.body&&e.scrollHeight>e.clientHeight+3&&e.clientHeight>0&&/auto|scroll/.test(s['overflow-y']))scrolls.push({selector:p,height:e.clientHeight,max:e.scrollHeight-e.clientHeight,top:e.scrollTop});
   for(const attr of ['src','href','poster','srcset','data-src','data-srcset'])if(e.hasAttribute(attr)&&(['img','source','video','audio','link','image','use','iframe'].includes(e.localName)))resources.push({selector:p,attribute:attr,value:e.getAttribute(attr),currentSrc:e.currentSrc||null,loaded:e.localName==='img'?e.complete&&e.naturalWidth>0:null,naturalSize:e.localName==='img'?[e.naturalWidth,e.naturalHeight]:null,visible:v});
   if(e.shadowRoot)unsupported.push({selector:p,kind:'open-shadow-root'});
   if(e.matches('iframe,canvas,video,audio,object,embed'))unsupported.push({selector:p,kind:e.localName});
 }
 const sheets=compact?[]:[...document.styleSheets].map(s=>{let rules=null;try{rules=[...s.cssRules].map(r=>r.cssText).join('\n')}catch{}return {href:s.href,owner:s.ownerNode?path(s.ownerNode):null,media:s.media.mediaText,disabled:s.disabled,rules};});
 const adopted=compact?[]:[...document.adoptedStyleSheets].map(s=>[...s.cssRules].map(r=>r.cssText).join('\n'));
 const animations=document.getAnimations().map(a=>({kind:a.constructor.name,name:a.animationName||a.transitionProperty||null,target:a.effect?.target?path(a.effect.target):null,timing:a.effect?.getTiming(),state:a.playState}));
 const fonts=[...document.fonts].map(f=>({family:f.family,weight:f.weight,style:f.style,status:f.status}));
 const tokens=Object.fromEntries([...getComputedStyle(document.documentElement)].filter(k=>k.startsWith('--')).map(k=>[k,getComputedStyle(document.documentElement).getPropertyValue(k)]));
 return {title:document.title,base:document.baseURI,html:compact?'':document.documentElement.outerHTML,doctype:document.doctype?.name||'html',viewport:[innerWidth,innerHeight],document:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],windowScroll:[scrollX,scrollY],bodyText:document.body.innerText,texts,elements,controls,scrolls,resources,unsupported,sheets,adopted,animations,fonts,tokens,truncated:all.length>limit,totalElements:all.length};
}
