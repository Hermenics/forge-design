// Browser-side evidence collector. Does not inject source into the replica.
// Stable references are kept only for the current capture session.
(() => {
  const saved = [];
  const nextPaint = () => Promise.race([new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))),new Promise((_,reject)=>setTimeout(()=>reject(new Error("Paint synchronization timed out")),3000))]);
  const clean = x => typeof x === 'number' && !Number.isFinite(x) ? String(x) : x;
  const obj = x => Object.fromEntries(Object.entries(x).map(([k,v])=>[k,clean(v)]));
  const label = el => !el ? null : (el.id ? '#'+el.id : el.tagName.toLowerCase() + (el.getAttribute('class') ? '.'+el.getAttribute('class').trim().split(/\s+/).slice(0,3).join('.') : ''));
  const rect = el => { const r=el.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height}; };
  function describe(a) {
    const e=a.effect, t=e?.target;
    return {target:label(t), pseudo:e?.pseudoElement || null, kind:a.constructor.name,
      name:a.animationName || a.transitionProperty || null, timeline:a.timeline?.constructor.name || null,
      rate:a.playbackRate, state:a.playState, time:clean(a.currentTime),
      timing:e ? obj(e.getTiming()) : null, computed:e ? obj(e.getComputedTiming()) : null,
      keyframes:e?.getKeyframes ? e.getKeyframes().map(obj) : []};
  }
  window.__wrMotion = {
    async prepare() {
      const all=document.getAnimations();
      const unsupported=[];
      const eligible=all.filter(a=>a.effect && a.timeline?.constructor.name==='DocumentTimeline' && typeof a.currentTime==='number' && a.playState!=='idle');
      const starts=eligible.map(a=>a.startTime).filter(v=>typeof v==='number');
      const first=starts.length?Math.min(...starts):null;
      for (const a of all) {
        if (!a.effect || a.timeline?.constructor.name!=='DocumentTimeline' || typeof a.currentTime!=='number' || a.playState==='idle') {unsupported.push(describe(a));continue;}
        const offset=first!==null && typeof a.startTime==='number' ? a.startTime-first : 0;
        saved.push({a, rate:a.playbackRate, offset, originalState:a.playState, originalTime:a.currentTime, originalStart:a.startTime});
        a.pause();
      }
      await Promise.race([Promise.all(saved.map(x=>x.a.ready)),new Promise((_,reject)=>setTimeout(()=>reject(new Error("Animation pause timed out")),3000))]);
      // Force a new compositor seek even if the first requested time is zero.
      for (const {a,offset,rate} of saved) a.currentTime=(1-offset)*rate;
      await nextPaint();
      return {animations:saved.map(x=>({...describe(x.a),offset:x.offset,originalState:x.originalState,originalTime:x.originalTime,originalStart:x.originalStart})),unsupported};
    },
    async seek(ms) {
      for (const {a,rate,offset} of saved) {a.currentTime=(ms-offset)*rate;}
      await nextPaint();
      return {active:saved.length, newAnimations:document.getAnimations().filter(a=>!saved.some(x=>x.a===a)).map(describe)};
    },
    sample(tracks) {
      const measured={};
      for (const [key,selector] of Object.entries(tracks)) {
        const nodes=document.querySelectorAll(selector);
        if(nodes.length!==1) {measured[key]={count:nodes.length};continue;}
        const el=nodes[0], s=getComputedStyle(el);
        measured[key]={count:1,bounds:rect(el),opacity:s.opacity,transform:s.transform,transformOrigin:s.transformOrigin,visibility:s.visibility,clipPath:s.clipPath,filter:s.filter};
      }
      return {clock:performance.now(),scroll:[scrollX,scrollY],viewport:[innerWidth,innerHeight], tracks:measured,
        animations:[...new Set([...saved.map(x=>x.a),...document.getAnimations()])].map(describe),
        surfaces:{canvas:document.querySelectorAll('canvas').length,video:document.querySelectorAll('video').length,svg:document.querySelectorAll('svg').length}};
    }
  };
})();
