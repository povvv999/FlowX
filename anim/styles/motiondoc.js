// Motion Doc: a documentary in motion graphics. Charcoal map table, film grain, letterbox bars,
// framed "evidence" panels with corner brackets, typewriter labels, a ticker under every number.
const MD = { bg: '#15171a', paper: '#e9e4d8', red: '#e63b2e', dim: '#7d8389' };
const TYPE = '"American Typewriter", "Courier New", monospace';
function brackets(x, y, w, h, p, col = MD.paper) {
  const L = 60 * easeOut(p); ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = 6; ctx.beginPath();
  for (const [cx, cy, sx, sy] of [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]]) { ctx.moveTo(cx + sx * L, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy + sy * L); }
  ctx.stroke(); ctx.restore();
}
function typeText(text, x, y, p, size, col, align = 'center') {
  const n = Math.round(text.length * clamp(p)); ctx.save(); ctx.font = `700 ${size}px ${TYPE}`; ctx.fillStyle = col; ctx.textAlign = align; ctx.textBaseline = 'middle';
  ctx.fillText(text.slice(0, n) + (p < 1 && Math.floor(p * 20) % 2 ? '_' : ''), x, y); ctx.restore();
}
defineStyle({
  name: 'Motion Doc', font: '"Helvetica Neue", Helvetica, Arial, sans-serif', accent: MD.red,
  palette: ['#e63b2e', '#e9b949', '#6f9fb8', '#8fb07a', '#e9e4d8'],
  iconLook: { mode: 'flat', line: '#15171a', lw: 4 },
  charLook: { shape: 'bean', body: '#4a5058', skin: '#4a5058', line: '#e9e4d8', lw: 5 },
  transition: 'wipe', transitionTime: .35,
  numberLook: { fill: MD.paper, size: 250 },
  headline: { fill: MD.paper, size: 86, y: 330, weight: 800, font: 'Didot, "Bodoni 72", Georgia, serif' },
  caption: { fill: MD.paper, hl: MD.red, weight: 800, y: 1500, size: 92 },
  ui: { handle: 'rgba(233,228,216,.6)', bar: MD.red },
  bg(t, s, L, i) {
    ctx.fillStyle = MD.bg; ctx.fillRect(0, 0, W, H);
    ctx.save(); ctx.strokeStyle = 'rgba(233,228,216,.06)'; ctx.lineWidth = 2; const off = (t * 12) % 90;
    for (let x = -off; x < W; x += 90) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
    for (let y = -off; y < H; y += 90) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
    ctx.strokeStyle = 'rgba(111,159,184,.14)';
    for (let k = 0; k < 7; k++) { ctx.beginPath(); for (let a = 0; a <= TAU + .1; a += .1) { const rr = 120 + k * 70 + vnoise(Math.cos(a) * 2 + i, Math.sin(a) * 2) * 60; const x = 760 + Math.cos(a) * rr, y = 1500 + Math.sin(a) * rr * .7; a ? ctx.lineTo(x, y) : ctx.moveTo(x, y); } ctx.stroke(); }
    ctx.restore();
    typeText(`FILE ${String(i + 1).padStart(2, '0')} / ${String(SC.length).padStart(2, '0')}`, 80, 215, prog(L, 0, .5), 30, MD.dim, 'left');
    typeText(`${t.toFixed(2).padStart(5, '0')}s`, W - 80, 215, 1, 30, MD.dim, 'right');
  },
  icon(name, x, y, size, t, o = {}) {
    if (size < 2) return; const w = size * 1.25;
    ctx.save(); ctx.fillStyle = MD.paper; ctx.fillRect(x - w / 2, y - w / 2, w, w);
    ctx.beginPath(); ctx.rect(x - w / 2, y - w / 2, w, w); ctx.clip(); ctx.strokeStyle = 'rgba(0,0,0,.06)'; ctx.lineWidth = 2; for (let k = -w; k < w; k += 18) { ctx.beginPath(); ctx.moveTo(x - w / 2 + k, y - w / 2); ctx.lineTo(x + k, y + w / 2); ctx.stroke(); } ctx.restore();
    drawIcon(name, x, y, size * .8, o); brackets(x - w / 2 - 22, y - w / 2 - 22, w + 44, w + 44, 1, MD.red);
  },
  tag(text, x, y, p, o = {}) {
    if (p <= 0) return; const left = o.align === 'left', e = easeOut(p);
    ctx.save(); ctx.fillStyle = MD.red; if (left) ctx.fillRect(x - 80, y - 34, 560 * e, 68); else ctx.fillRect(x - 340 * e, y - 34, 680 * e, 68); ctx.restore();
    typeText(String(text).toUpperCase(), left ? x - 60 : x, y, prog(p, .3, 1), 40, '#fff', left ? 'left' : 'center');
  },
  number(text, x, y, p, t) {
    ctx.save(); ctx.globalAlpha = clamp(p * 2); const size = fitFont(text, STYLE.font, 900, 250, W - 160); ctx.font = `900 ${size}px ${STYLE.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = MD.paper; ctx.fillText(text, x, y); ctx.restore();
    ctx.fillStyle = MD.red; ctx.fillRect(x - 380 * easeOut(p), y + 150, 760 * easeOut(p), 10);
    for (let k = 0; k <= 19 * easeOut(p); k++) ctx.fillRect(x - 380 + k * 40, y + 150, 3, k % 5 ? 18 : 36);
  },
  bubble(x, y, r, icon, p, t) { if (p <= 0) return; STYLE.icon(icon, x, y, r * 1.3 * back(p), t); },
  fx(t, s, L) { grain(t, .05, 3); vignette(.55); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, 120); ctx.fillRect(0, H - 90, W, 90); },
});
