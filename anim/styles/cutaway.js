// Cutaway: hand-drawn ink on paper. Things get sliced open in a magnifier lens with a dashed callout,
// lines boil like real hand animation, scenes turn like notebook pages.
let PAPER_C = null;
function paperBg() {
  if (PAPER_C) return PAPER_C;
  PAPER_C = document.createElement('canvas'); PAPER_C.width = W; PAPER_C.height = H;
  const p = PAPER_C.getContext('2d'), r = rng(11);
  p.fillStyle = '#f4ecd8'; p.fillRect(0, 0, W, H);
  for (let k = 0; k < 60000; k++) { p.fillStyle = r() < .5 ? 'rgba(90,70,50,.06)' : 'rgba(255,255,255,.1)'; p.fillRect(r() * W, r() * H, 2, 2); }
  p.strokeStyle = 'rgba(70,120,170,.16)'; p.lineWidth = 2; for (let y = 160; y < H; y += 64) { p.beginPath(); p.moveTo(0, y); p.lineTo(W, y); p.stroke(); }
  p.strokeStyle = 'rgba(200,60,60,.25)'; p.beginPath(); p.moveTo(110, 0); p.lineTo(110, H); p.stroke();
  return PAPER_C;
}
const INK = '#2b2622';
function wob(t) { return Math.floor(t * 30 / 4); }           // boil: new wobble ~7.5x a second
function inkCircle(x, y, r, t, seed, w = 7, col = INK) {
  ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = w; ctx.lineCap = 'round'; ctx.beginPath();
  const b = wob(t);
  for (let k = 0; k <= 40; k++) { const a = k / 40 * TAU + .1, rr = r + (hash2(k, b + seed) - .5) * 8; const px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr; k ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }
  ctx.stroke(); ctx.restore();
}
function hatchCircle(x, y, r, t) {
  ctx.save(); ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.clip(); ctx.strokeStyle = 'rgba(43,38,34,.18)'; ctx.lineWidth = 3;
  for (let k = -r * 2; k < r * 2; k += 22) { ctx.beginPath(); ctx.moveTo(x + k - r, y - r); ctx.lineTo(x + k + r, y + r); ctx.stroke(); } ctx.restore();
}
defineStyle({
  name: 'Cutaway', font: '"Marker Felt", "Chalkboard SE", "Comic Sans MS", sans-serif', accent: '#d6453d',
  palette: ['#e8604c', '#f2c14e', '#6aa6d6', '#86c06c', '#fffaf0'],
  iconLook: { mode: 'flat', line: INK, lw: 7 },
  charLook: { shape: 'stick', line: INK, head: '#fffaf0', lw: 7 },
  transition: 'page', transitionTime: .45,
  tagLook: { bg: '#f2c14e', fg: INK, size: 46, radius: 6, rot: -.03, shadow: 'rgba(43,38,34,.25)', line: INK, lw: 4 },
  numberLook: { fill: '#d6453d', stroke: INK, strokeW: 10, size: 240 },
  headline: { fill: INK, size: 100, y: 290, upper: true },
  caption: { fill: INK, hl: '#d6453d', weight: 700, y: 1530, size: 104 },
  ui: { handle: 'rgba(43,38,34,.7)', bar: '#d6453d' },
  bg(t, s, L, i) {
    ctx.drawImage(paperBg(), 0, 0);
    // a doodled margin sketch so the page never feels empty
    ctx.save(); ctx.globalAlpha = .25; drawIcon(['star', 'bolt', 'question', 'eye'][i % 4], 960, 1700, 90, { rot: .2 }); ctx.restore();
  },
  icon(name, x, y, size, t, o = {}) {
    if (size < 2) return;
    ctx.save(); ctx.translate(x, y); ctx.rotate((hash2(wob(t), 3) - .5) * .03); drawIcon(name, 0, 0, size, o); ctx.restore();
  },
  kinds: {
    // the signature move: the object sits in the world, then a lens zooms in on its insides
    object(s, L, t, st) {
      const a = s.anim || {}, p = prog(L, .05, .5), lens = prog(L, .6, 1.1);
      st.icon(a.icon, 330, 1050, 300 * back(p), t);
      if (lens > 0) {
        const lx = 650, ly = 720, r = 270 * back(lens);
        ctx.save(); ctx.setLineDash([16, 14]); ctx.strokeStyle = INK; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(400, 960); ctx.lineTo(lx - r * .6, ly + r * .7); ctx.stroke(); ctx.restore();
        ctx.save(); ctx.fillStyle = '#fffaf0'; ctx.beginPath(); ctx.arc(lx, ly, r, 0, TAU); ctx.fill(); hatchCircle(lx, ly, r, t);
        ctx.beginPath(); ctx.arc(lx, ly, r, 0, TAU); ctx.clip();
        drawIcon(a.icon2 || a.icon, lx, ly + Math.sin(t * 2) * 8, r * 1.5, { rot: Math.sin(t * 1.3) * .06 });
        ctx.restore(); inkCircle(lx, ly, r, t, 1, 9);
      }
      if (a.label) st.tag(a.label, 540, 1290, prog(L, .9, 1.3));
    },
  },
  bubble(x, y, r, icon, p, t) { bubble(x, y, r, icon, p, { bg: '#fffaf0', line: INK, lw: 7, thought: true }); },
  fx(t, s, L) { // scribbled underline under the headline, drawn on
    const p = prog(L, .15, .55); if (p <= 0 || !s.show) return;
    ctx.save(); ctx.strokeStyle = '#d6453d'; ctx.lineWidth = 9; ctx.lineCap = 'round'; ctx.beginPath();
    for (let k = 0; k <= 30 * p; k++) { const x = 200 + k / 30 * 680, y = 360 + Math.sin(k * .7) * 5 + (hash2(k, wob(t)) - .5) * 4; k ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
    ctx.stroke(); ctx.restore();
  },
});
