/* Browser-side evidence only; no remote markup is executed by this inspector. */
(options => {
  const limits = { elements: options.maxElements || 20000, text: 10000, assets: 4000, svg: 500, sections: 120 };
  const counts = { elements: 0, visible: 0, text: 0, assets: 0, svg: 0, sections: 0 };
  const cap = new Set();
  const clean = s => String(s ?? '').replace(/\s+/gu, ' ').trim();
  const rect = e => { const r = e.getBoundingClientRect(); return { x: +(r.x+scrollX).toFixed(2), y: +(r.y+scrollY).toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) }; };
  const visible = e => {
    if (!e.getClientRects().length) return false;
    const s = getComputedStyle(e);
    if (s.visibility !== 'visible' || s.display === 'none') return false;
    // checkVisibility handles opacity/hidden ancestors where available.
    return !e.checkVisibility || e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true});
  };
  const locator = e => {
    const parts = []; let node = e;
    while (node && node.nodeType === 1 && parts.length < 18) {
      if (node.id && document.querySelectorAll('#'+CSS.escape(node.id)).length === 1) { parts.unshift('#'+CSS.escape(node.id)); break; }
      let i = 1, sib = node; while ((sib = sib.previousElementSibling)) if (sib.localName === node.localName) i++;
      parts.unshift(`${CSS.escape(node.localName)}:nth-of-type(${i})`); node = node.parentElement;
    }
    return parts.join(' > ');
  };
  const styleKeys = ['display','position','boxSizing','width','height','minWidth','maxWidth','padding','margin','gap','gridTemplateColumns','flexDirection','justifyContent','alignItems','overflow','fontFamily','fontSize','fontWeight','fontStyle','lineHeight','letterSpacing','textAlign','textTransform','color','backgroundColor','backgroundImage','backgroundSize','backgroundPosition','backgroundRepeat','border','borderRadius','boxShadow','opacity','transform','objectFit','objectPosition','aspectRatio','filter','clipPath','maskImage','zIndex'];
  const styles = s => Object.fromEntries(styleKeys.map(k => [k,s[k] || '']));
  const absolute = u => { if (!u) return null; try { return new URL(u,document.baseURI).href; } catch { return null; } };
  const cssUrls = s => [...String(s || '').matchAll(/url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)/g)].map(m=>absolute(m[1] ?? m[2] ?? m[3].trim())).filter(Boolean);
  const assets=[], texts=[], elements=[], svgs=[], sections=[], controls=[];
  const add = (arr,kind,item) => { counts[kind]++; if(arr.length<limits[kind]) arr.push(item); else cap.add(kind); };
  const walk = document.createTreeWalker(document.body || document.documentElement,NodeFilter.SHOW_ELEMENT);
  let e=walk.currentNode;
  while(e) {
    counts.elements++;
    if(counts.elements>limits.elements){cap.add('elements');break;}
    if(!['script','style','noscript','template'].includes(e.localName) && visible(e)) {
      counts.visible++;
      const tag=e.localName, s=getComputedStyle(e), bounds=rect(e), selector=locator(e);
      const base={selector,tag,bounds};
      if(e.matches('a,button,input,select,textarea,summary,[role=button],[role=tab],[role=menuitem],[role=link]')) {
        controls.push({...base,text:clean(e.getAttribute('aria-label')||e.innerText||e.getAttribute('placeholder')||''),role:e.getAttribute('role')||tag,expanded:e.getAttribute('aria-expanded'),selected:e.getAttribute('aria-selected'),disabled:e.matches(':disabled,[aria-disabled=true]'),options:tag==='select'?[...e.options].map(o=>clean(o.textContent)):undefined});
      }
      if(tag==='img') add(assets,'assets',{...base,kind:'img',url:absolute(e.currentSrc||e.getAttribute('src')),alt:e.alt,natural:[e.naturalWidth,e.naturalHeight],fit:s.objectFit,position:s.objectPosition,loaded:e.complete&&e.naturalWidth>0});
      if(tag==='video'&&e.poster) add(assets,'assets',{...base,kind:'poster',url:absolute(e.poster),fit:s.objectFit,position:s.objectPosition});
      if(tag==='canvas'||tag==='video') add(assets,'assets',{...base,kind:tag,url:null,requires_manual:true});
      for(const pseudo of ['', '::before','::after','::marker']){
        const ps=pseudo?getComputedStyle(e,pseudo):s;
        if(pseudo && ['none','normal'].includes(ps.content)) continue;
        if(pseudo && ps.content && ps.content !== '""') add(texts,'text',{...base,text:ps.content,role:pseudo});
        for(const prop of ['backgroundImage','maskImage','borderImageSource','listStyleImage','content']){
          for(const url of cssUrls(ps[prop])) add(assets,'assets',{...base,kind:prop+pseudo,url,position:ps.backgroundPosition,fit:ps.backgroundSize});
        }
      }
      if(tag==='svg' && !e.ownerSVGElement) add(svgs,'svg',{...base,markup:e.outerHTML,viewBox:e.getAttribute('viewBox'),label:e.getAttribute('aria-label')});
      if(tag==='use') {
        const raw=e.getAttribute('href')||e.getAttribute('xlink:href');
        if(raw && !raw.startsWith('#')) add(assets,'assets',{...base,kind:'svg-use',url:absolute(raw)});
      }
      // Preserve CSS-based art, geometry and text metrics; avoid dumping every computed property.
      if(!e.closest('svg') || tag==='svg') elements.push({...base,style:styles(s),pseudo:['::before','::after'].map(p=>{const v=getComputedStyle(e,p);return {kind:p,content:v.content,style:styles(v)}}).filter(p=>!['none','normal'].includes(p.content))});
      if(e.matches('header,main,section,article,footer,nav,[role=main],[role=region]') && bounds.h>20){
        const h=e.querySelector('h1,h2,h3,h4,[role=heading]');
        add(sections,'sections',{...base,label:clean(e.getAttribute('aria-label')||h?.innerText||''),role:e.getAttribute('role')||tag});
      }
    }
    e=walk.nextNode();
  }
  const normalText=[];
  const tw=document.createTreeWalker(document.body||document.documentElement,NodeFilter.SHOW_TEXT); let t;
  while((t=tw.nextNode())) {
    const parent=t.parentElement, text=clean(t.textContent);
    if(!parent||!text||parent.closest('script,style,noscript,template,svg,textarea,option')||!visible(parent)) continue;
    const range=document.createRange();range.selectNodeContents(t);const r=range.getBoundingClientRect();if(!r.width||!r.height)continue;
    if(normalText.length+texts.length>=limits.text){cap.add('text');break;}
    normalText.push({selector:locator(parent),tag:parent.localName,bounds:{x:r.x+scrollX,y:r.y+scrollY,w:r.width,h:r.height},text,role:parent.getAttribute('role')||parent.localName});
  }
  counts.text+=normalText.length;
  texts.unshift(...normalText);
  const sheets=[...document.styleSheets].map(sheet=>{let fonts=[];let accessible=true;try{const visit=rules=>{for(const r of rules){if(r.type===CSSRule.FONT_FACE_RULE) fonts.push(r.cssText);else if(r.cssRules)visit(r.cssRules)}};visit(sheet.cssRules)}catch{accessible=false}return{url:sheet.href,accessible,font_rules:fonts}});
  return {title:document.title, page_size:[document.documentElement.scrollWidth,document.documentElement.scrollHeight], viewport:[innerWidth,innerHeight], scroll:[scrollX,scrollY], counts, truncated:[...cap], text_blocks:texts, controls, assets, inline_svgs:svgs, elements, sections, fonts:[...document.fonts].map(f=>({family:f.family,weight:f.weight,style:f.style,status:f.status})), stylesheets:sheets, source_links:[...document.querySelectorAll('a[href],link[href]')].map(x=>x.href).filter(x=>/github\.com|gitlab\.com|codeberg\.org|bitbucket\.org/i.test(x)).slice(0,50)};
})
