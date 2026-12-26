// Small SVG helpers shared by the pictures.
const NS = 'http://www.w3.org/2000/svg';
const svg = document.querySelector('svg');
function el(tag, attrs = {}, text, parent = svg) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  parent.appendChild(e);
  return e;
}
const line = (d, stroke = 'var(--ink)', w = 2.5, more = {}) =>
  el('path', { d, fill: 'none', stroke, 'stroke-width': w, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...more });
const rect = (x, y, w, h, fill, r = 0, more = {}) => el('rect', { x, y, width: w, height: h, rx: r, fill, ...more });
const text = (x, y, s, size = 18, o = {}) =>
  el('text', { x, y, 'font-size': size, 'letter-spacing': '-0.01em', 'font-weight': o.w || 450, 'text-anchor': o.a || 'start',
    ...(o.mono ? { style: `font-family:"JetBrains Mono","DejaVu Sans Mono",monospace;fill:${o.c || 'var(--ink)'}` } : { style: `fill:${o.c || 'var(--ink)'}` }) }, s);
const hex = (n) => '0x' + n.toString(16).toUpperCase().padStart(2, '0');
function arrow(x, y, dir, c = 'var(--ink)', s = 11) {
  const p = { r: [[0, 0], [-s, -s * .45], [-s, s * .45]], l: [[0, 0], [s, -s * .45], [s, s * .45]],
    d: [[0, 0], [-s * .45, -s], [s * .45, -s]], u: [[0, 0], [-s * .45, s], [s * .45, s]] }[dir];
  el('polygon', { points: p.map(([a, b]) => `${x + a},${y + b}`).join(' '), fill: c });
}
