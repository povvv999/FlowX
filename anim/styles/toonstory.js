// Toon Story: a bouncy cartoon with a recurring hero. Thick outlines, saturated colours, squash and
// stretch on everything, comic bursts behind things, speed lines, iris cuts.
const TS = { ink: '#1a1a1a', yel: '#ffd400', red: '#ff3b3b', blue: '#2fa4ff' };
function burst(x, y, r, col, t, p) {
  if (p <= 0) return; ctx.save(); ctx.translate(x, y); ctx.rotate(t * .4); ctx.scale(back(p), back(p));
  ctx.fillStyle = col; ctx.strokeStyle = TS.ink; ctx.lineWidth = 8; ctx.beginPath();
  for (let k = 0; k < 28; k++) { const rr = k % 2 ? r * .72 : r, a = k / 28 * TAU; k ? ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr) : ctx.moveTo(rr, 0); }
  ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
}
function dots(col) { ctx.fillStyle = col; for (let y = 0; y < H; y += 44) for (let x = (y / 44) % 2 ? 22 : 0; x < W; x += 44) { ctx.beginPath(); ctx.arc(x, y, 6, 0, TAU); ctx.fill(); } }
defineStyle({
  name: 'Toon Story', font: '"Arial Rounded MT Bold", "Chalkboard SE", "Arial Black", sans-serif', accent: TS.yel,
  palette: ['#ff3b3b', '#ffd400', '#2fa4ff', '#3ddc6a', '#ffffff'],
  iconLook: { mode: 'flat', line: TS.ink, lw: 8 },
  charLook: { shape: 'blob', body: '#ff3b3b', skin: '#ffd2a6', line: TS.ink, lw: 9, hair: '#2b1a12' },
  transition: 'iris', transitionTime: .4, host: true, hostX: 870,
  tagLook: { bg: TS.yel, fg: TS.ink, line: TS.ink, lw: 7, size: 48, shadow: TS.ink },
  numberLook: { fill: TS.yel, stroke: TS.ink, strokeW: 20, size: 240 },
  headline: { fill: '#fff', stroke: TS.ink, strokeW: 16, size: 98, y: 300 },
  caption: { fill: '#fff', hl: TS.yel, stroke: TS.ink, strokeW: 16, y: 1540, size: 104 },
  ui: { handle: '#fff', handleStroke: TS.ink, bar: TS.yel },
  groundY: 1300,
  bg(t, s, L, i) {
    const place = (s.anim || {}).place;
    const [a, b] = PLACE_SKY[place] || [['#7fd3ff', '#bff0ff'], ['#ffb86b', '#ffe3a3'], ['#c49bff', '#ead9ff']][i % 3];
    sky(a, b); ctx.globalAlpha = .12; dots('#ffffff'); ctx.globalAlpha = 1;
    ctx.fillStyle = place === 'ocean' ? '#2a7fd6' : place === 'space' ? '#55506e' : '#64d36a'; ctx.strokeStyle = TS.ink; ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(-20, 1290); ctx.quadraticCurveTo(540, 1240 + Math.sin(i) * 30, W + 20, 1290); ctx.lineTo(W + 20, H + 20); ctx.lineTo(-20, H + 20); ctx.closePath(); ctx.fill(); ctx.stroke();
    const r = rng(i * 13 + 1);
    for (let k = 0; k < 3; k++) { const x = 120 + k * 420 + r() * 60, sq = 1 + Math.sin(t * 4 + k) * .04;
      ctx.save(); ctx.translate(x, 1272); ctx.scale(1 / sq, sq); ctx.fillStyle = '#2fb24f'; ctx.strokeStyle = TS.ink; ctx.lineWidth = 8; ctx.beginPath(); ctx.arc(0, -70, 70, Math.PI, 0); ctx.lineTo(70, 0); ctx.lineTo(-70, 0); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore(); }
  },
  icon(name, x, y, size, t, o = {}) { if (size < 2) return; const sq = 1 + Math.sin(t * 6) * .05; drawIcon(name, x, y, size, Object.assign({ sx: 1 / sq, sy: sq }, o)); },
  char(x, y, sc, o) { const sq = Math.sin((o.t || 0) * 7) * .04 + (o.talk || 0) * .03; drawChar(x, y, sc, Object.assign({}, this.charLook, o, { squash: sq })); },
  stage(x, y, p, t) { burst(x, y, 330, TS.yel, t, p); },
  vs(x, y, p, t) { burst(x, y, 110, TS.red, t, p); if (p > 0) { ctx.save(); ctx.font = `900 64px ${STYLE.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineWidth = 10; ctx.strokeStyle = TS.ink; ctx.strokeText('VS', x, y); ctx.fillStyle = '#fff'; ctx.fillText('VS', x, y); ctx.restore(); } },
  fx(t, s, L) {
    const p = 1 - prog(L, 0, .45); if (p <= 0) return; ctx.save(); ctx.strokeStyle = `rgba(255,255,255,${.7 * p})`; ctx.lineWidth = 6;
    const r = rng(Math.floor(t * 20)); for (let k = 0; k < 26; k++) { const a = r() * TAU; ctx.beginPath(); ctx.moveTo(540 + Math.cos(a) * 600, 900 + Math.sin(a) * 600); ctx.lineTo(540 + Math.cos(a) * 1300, 900 + Math.sin(a) * 1300); ctx.stroke(); }
    ctx.restore();
  },
});
