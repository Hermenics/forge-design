// Evaluate only directly painted text on opaque solid DOM backgrounds.
// Other cases need the rendered review (SVG, images, translucent and layered surfaces).
section => {
  function rgb(value) {
    const match = /^rgb\((\d+), (\d+), (\d+)\)$/.exec(value);
    return match && match.slice(1).map(Number);
  }
  function luminance(value) {
    const [r,g,b] = value.map(v => v / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return .2126*r + .7152*g + .0722*b;
  }
  const measured = [];
  for (const node of section.querySelectorAll('*')) {
    if (!(node instanceof HTMLElement) || !node.getClientRects().length) continue;
    const text = Array.from(node.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    if (!text) continue;
    const s = getComputedStyle(node);
    const fg = rgb(s.color);
    if (!fg || s.visibility !== 'visible' || s.opacity !== '1') continue;
    let bg;
    for (let current=node; current; current=current.parentElement) {
      const style = getComputedStyle(current);
      if (style.backgroundImage !== 'none') break;
      if (style.backgroundColor === 'rgba(0, 0, 0, 0)') continue;
      bg = rgb(style.backgroundColor);
      break;
    }
    if (!bg) continue;
    const a = luminance(fg), b = luminance(bg);
    const ratio = (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
    const threshold = parseFloat(s.fontSize) >= (Number(s.fontWeight) >= 700 ? 18.67 : 24) ? 3 : 4.5;
    measured.push({text:text.slice(0,65),fg,bg,ratio,threshold});
  }
  return measured;
}
