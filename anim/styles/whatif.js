// What If: big hypothetical scenarios in space. A slowly turning planet, deep starfield, a little
// astronaut host, things glow and the screen flashes white on every cut.
const WI = { gold: '#ffcc33', blue: '#5ec8ff', deep: '#04030c' };
function planetEarth(x, y, r, t, state) {
  ctx.save(); glow(x, y, r * 1.35, state === 'fire' ? '#ff6a2a' : '#5ec8ff', .35);
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.clip();
  ctx.fillStyle = state === 'fire' ? '#7a1f0f' : state === 'ice' ? '#d6ecff' : '#1d6fd1'; ctx.fillRect(x - r, y - r, r * 2, r * 2);
  const land = state === 'fire' ? '#ff6a2a' : state === 'ice' ? '#ffffff' : '#4fbf6a';
  for (let k = 0; k < 9; k++) { const ph = ((k * .7 + t * .05) % 2) - .5, lx = x + ph * r * 2.4, ly = y + (hash2(k, 4) - .5) * r * 1.6; ctx.fillStyle = land; ctx.beginPath(); ctx.ellipse(lx, ly, r * (.18 + hash2(k, 9) * .25), r * (.1 + hash2(k, 2) * .18), k, 0, TAU); ctx.fill(); }
  const sh = ctx.createRadialGradient(x - r * .4, y - r * .4, r * .2, x, y, r * 1.05); sh.addColorStop(0, 'rgba(255,255,255,.18)'); sh.addColorStop(.6, 'rgba(0,0,0,0)'); sh.addColorStop(1, 'rgba(0,0,10,.7)'); ctx.fillStyle = sh; ctx.fillRect(x - r, y - r, r * 2, r * 2);
  ctx.restore();
}
defineStyle({
  name: 'What If', font: 'Futura, "Avenir Next", "Helvetica Neue", sans-serif', accent: '#ffffff',
  palette: ['#ff6a4d', '#ffcc33', '#5ec8ff', '#6ee08a', '#ffffff'],
  iconLook: { mode: 'flat', line: '#0b0a1a', lw: 5 },
  charLook: { shape: 'blob', body: '#eef2f7', skin: '#ffe0bd', line: '#0b0a1a', lw: 6, hair: null },
  transition: 'flash', transitionTime: .35,
  tagLook: { bg: 'rgba(255,255,255,.12)', fg: '#fff', line: 'rgba(255,255,255,.5)', lw: 3, size: 44 },
  numberLook: { fill: WI.gold, glow: WI.gold, size: 230 },
  headline: { fill: '#fff', size: 92, y: 300 },
  caption: { fill: '#fff', hl: WI.gold, stroke: 'rgba(0,0,0,.6)', strokeW: 10, y: 1540, size: 100 },
  ui: { handle: 'rgba(255,255,255,.7)', bar: WI.gold },
  groundY: 1330,
  bg(t, s, L, i) {
    sky(WI.deep, '#16113a');
    const r = rng(5); for (let k = 0; k < 260; k++) { const z = r(), x = (r() * W + t * 8 * z) % W, y = r() * H; ctx.fillStyle = `rgba(255,255,255,${.25 + z * .7 * (.7 + .3 * Math.sin(t * 3 + k))})`; ctx.fillRect(x, y, 1 + z * 3, 1 + z * 3); }
    glow(250, 500, 500, '#8a4dff', .16); glow(900, 1300, 600, '#ff4d8d', .1);
    const ic = (s.anim || {}).icon || '';
    const state = /fire|heat|sun|volcano/.test(ic) ? 'fire' : /snow|ice|cold/.test(ic) ? 'ice' : 'normal';
    planetEarth(540, 1900, 760, t, state);
    if (i === 0) { const p = back(prog(L, 0, .45)); ctx.save(); ctx.translate(540, 175); ctx.scale(p, p); pill('WHAT IF...?', 0, 0, { size: 52, bg: WI.gold, fg: '#0b0a1a' }); ctx.restore(); }
  },
  icon(name, x, y, size, t, o = {}) { if (size < 2) return; glow(x, y, size * .8, '#ffffff', .12); drawIcon(name, x, y, size, o); },
  char(x, y, sc, o) { // astronaut: the round host with a glass helmet and a backpack
    ctx.save(); ctx.fillStyle = '#b8c2cf'; ctx.beginPath(); ctx.roundRect(x - 120 * sc, y - 300 * sc, 240 * sc, 180 * sc, 30 * sc); ctx.fill(); ctx.restore();
    drawChar(x, y, sc, Object.assign({}, this.charLook, o));
    ctx.save(); ctx.strokeStyle = 'rgba(200,235,255,.9)'; ctx.lineWidth = 10 * sc; ctx.fillStyle = 'rgba(160,220,255,.15)'; ctx.beginPath(); ctx.arc(x, y - 345 * sc, 135 * sc, 0, TAU); ctx.fill(); ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,.5)'; ctx.beginPath(); ctx.ellipse(x - 60 * sc, y - 400 * sc, 26 * sc, 14 * sc, -.6, 0, TAU); ctx.fill(); ctx.restore();
  },
  bubble(x, y, r, icon, p, t) { bubble(x, y, r, icon, p, { bg: 'rgba(255,255,255,.92)', line: WI.blue, lw: 6, thought: true }); },
  stage(x, y, p, t) { if (p <= 0) return; ctx.save(); ctx.strokeStyle = rgba('#5ec8ff', .5 * p); ctx.lineWidth = 4; for (let k = 0; k < 3; k++) { ctx.beginPath(); ctx.ellipse(x, y, (300 + k * 50) * easeOut(p), (80 + k * 14) * easeOut(p), -.2, t * .5 + k, t * .5 + k + 4.4); ctx.stroke(); } ctx.restore(); },
});
