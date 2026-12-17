// kit.js - the shared animation engine every FlowX style is drawn with.
// Ideas and the render contract come from iart-ai/javascript-animation-skills (MIT): draw(frame) is a
// pure function of time, no Math.random, back-to-front drawing, rounded forms, eased motion.
//
// window.DATA (set by render.mjs before the page loads):
//   { style, total, fps, handle, title,
//     scenes: [{ say, show, anim:{kind, icon, icon2, label, label2, number, mood, place, items}, start, end, words:[[w,s,e]], chunks:[[[w,s,e]...]] }] }
// A style file sets window.STYLE (see styles/*.js) and only draws; timing, layout and captions live here.
'use strict';
const W = 1080, H = 1920;
const DATA = window.DATA || { total: 6, fps: 30, handle: '@demo', scenes: [] };
const FPS = DATA.fps || 30, FRAMES = Math.max(1, Math.ceil(DATA.total * FPS));
const WIDE = !!DATA.wide, WW = 1920, WH = 1080;
const cv = document.getElementById('c'); cv.width = WIDE ? WW : W; cv.height = WIDE ? WH : H;
// Wide (5-minute videos): the scene fills the whole 16:9 frame. 2D styles still lay out on the tall
// 1080x1920 page: their background is stretched sideways to fill the width (horizon and floor lines stay
// put) and everything else is drawn at its normal size in the middle. 3D styles just use a wide camera.
const STAGE = cv;
let ctx = STAGE.getContext('2d');
const OUT = WIDE ? ctx : null;
const SW = WIDE ? WW : W, SH = WIDE ? WH : H;          // the size of the picture actually being drawn

// ---------------------------------------------------------------- math
const TAU = Math.PI * 2;
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
const easeOut = t => 1 - Math.pow(1 - clamp(t), 3);
const easeIn = t => Math.pow(clamp(t), 3);
const back = t => { t = clamp(t); const c = 1.7; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
const elastic = t => { t = clamp(t); return t === 0 || t === 1 ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - .75) * TAU / 3) + 1; };
const prog = (t, a, b) => clamp((t - a) / (b - a));
function hash2(a, b) {
  let n = Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263);
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}
function vnoise(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  return lerp(lerp(hash2(xi, yi), hash2(xi + 1, yi), u), lerp(hash2(xi, yi + 1), hash2(xi + 1, yi + 1), u), v);
}
function rng(seed) { let a = seed | 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const strSeed = s => { let h = 7; for (const ch of String(s)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return h >>> 0; };
const rgbOf = h => h[0] === '#' ? [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16)) : (h.match(/\d+/g) || [0, 0, 0]).slice(0, 3).map(Number);
const tint = (h, k) => `rgb(${rgbOf(h).map(v => Math.round(k < 1 ? v * k : v + (255 - v) * (k - 1))).join(',')})`;
const rgba = (h, a) => `rgba(${rgbOf(h).join(',')},${a})`;

// ---------------------------------------------------------------- timeline
const SC = DATA.scenes;
// long videos stay simple: drop the little word pills on objects (keep a label only when it is the big number itself)
if (WIDE) for (const s of SC) { const a = s.anim; if (a && a.label && !(a.kind === 'number' && !a.number)) delete a.label; }
function sceneAt(t) {
  let i = 0;
  for (let k = 0; k < SC.length; k++) if (t >= SC[k].start - (k ? 0.12 : 0)) i = k;
  const s = SC[i] || { start: 0, end: DATA.total, anim: {}, words: [], chunks: [] };
  const end = SC[i + 1] ? SC[i + 1].start : DATA.total;
  return { i, s, local: t - s.start, dur: Math.max(.5, end - s.start), p: clamp((t - s.start) / Math.max(.5, end - s.start)) };
}
// how open the mouth is right now: wobbles while a word is being spoken
function talk(t) {
  for (const s of SC) for (const [, a, b] of s.words || []) if (t >= a && t < b) return .35 + .65 * Math.abs(Math.sin((t - a) * 23));
  return 0;
}
// seconds into the scene at which the k-th of n beats lands, following the narration
function beat(s, k, n) {
  const w = s.words || []; if (!w.length) return s.start + (s.end - s.start) * k / n;
  return w[Math.min(w.length - 1, Math.floor(w.length * k / n))][1];
}
function activeChunk(s, t) {
  let act = null;
  for (const ch of s.chunks || []) if (ch[0][1] <= t && t < ch[ch.length - 1][2] + .08) act = ch;
  const last = (s.chunks || [])[s.chunks.length - 1];
  if (!act && last && last[last.length - 1][2] <= t && t < s.end + .15) act = last;
  return act;
}

// ---------------------------------------------------------------- text
function fitFont(text, family, weight, start, maxW, min = 30) {
  let size = start;
  ctx.font = `${weight} ${size}px ${family}`;
  while (size > min && ctx.measureText(text).width > maxW) { size -= 3; ctx.font = `${weight} ${size}px ${family}`; }
  return size;
}
function wrapLines(text, maxW) {
  const words = text.split(/\s+/), out = []; let cur = '';
  for (const w of words) { const n = cur ? cur + ' ' + w : w; if (ctx.measureText(n).width > maxW && cur) { out.push(cur); cur = w; } else cur = n; }
  if (cur) out.push(cur); return out;
}
function rrect(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, Math.min(r, h / 2, w / 2)); }

// default caption: the 1-3 words being said, current word in the highlight colour, a little pop
function drawCaption(t, s, st) {
  const ch = activeChunk(s, t); if (!ch) return;
  const c = st.caption || {};
  const fam = c.font || st.font, wt = c.weight || 900, up = c.upper !== false;
  const text = ch.map(w => w[0]).join(' '), shown = up ? text.toUpperCase() : text;
  let size = fitFont(shown, fam, wt, c.size || 104, W - 150);
  const pop = .85 + .15 * back((t - ch[0][1]) / .16);
  size = Math.round(size * pop); ctx.font = `${wt} ${size}px ${fam}`;
  const total = ctx.measureText(shown).width, y = c.y || 1500;
  let x = (W - total) / 2;
  if (c.box) { ctx.save(); if (c.boxShadow) { ctx.shadowColor = c.boxShadow; ctx.shadowBlur = 40; ctx.shadowOffsetY = 12; }
    ctx.fillStyle = c.box; rrect(x - 40, y - size * .8, total + 80, size * 1.55, c.radius ?? 28); ctx.fill(); ctx.restore(); }
  ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  for (const [w, ws, we] of ch) {
    const word = up ? w.toUpperCase() : w, on = ws <= t && t < we + .05, ww = ctx.measureText(word).width;
    if (on && c.hlBox) { ctx.fillStyle = c.hlBox; rrect(x - 12, y - size * .62, ww + 24, size * 1.2, 16); ctx.fill(); }
    if (c.stroke && !(on && c.hlBox)) { ctx.strokeStyle = c.stroke; ctx.lineWidth = c.strokeW || Math.max(8, size / 9); ctx.strokeText(word, x, y); }
    if (c.glow && on) { ctx.save(); ctx.shadowColor = c.glow; ctx.shadowBlur = 30; }
    ctx.fillStyle = on ? (c.hl || '#FFE14D') : (c.fill || '#fff'); ctx.fillText(word, x, y);
    if (c.glow && on) ctx.restore();
    x += ctx.measureText(word + ' ').width;
  }
}
// default headline: the scene's "show" words, slid in at the top
function drawHeadline(text, local, st) {
  if (!text) return;
  const h = st.headline || {}, fam = h.font || st.font, wt = h.weight || 900;
  const k = easeOut(local / .4), y0 = h.y || 330;
  const up = h.upper !== false ? text.toUpperCase() : text;
  const size = fitFont(up, fam, wt, h.size || 96, W - 170, 54);
  ctx.save(); ctx.globalAlpha = k; ctx.font = `${wt} ${size}px ${fam}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  if (h.spacing) ctx.letterSpacing = h.spacing + 'px';
  const lines = wrapLines(up, W - 170), y = y0 - (1 - k) * 50;
  lines.forEach((ln, j) => {
    const yy = y + j * size * 1.12;
    if (h.box) { const w = ctx.measureText(ln).width; ctx.fillStyle = h.box; rrect(W / 2 - w / 2 - 30, yy - size * .66, w + 60, size * 1.3, h.radius ?? 20); ctx.fill(); }
    if (h.stroke) { ctx.strokeStyle = h.stroke; ctx.lineWidth = h.strokeW || 12; ctx.lineJoin = 'round'; ctx.strokeText(ln, W / 2, yy); }
    ctx.fillStyle = h.fill || '#fff'; ctx.fillText(ln, W / 2, yy);
  });
  ctx.restore();
}
function pill(text, x, y, o = {}) {
  const size = o.size || 46, fam = o.font || STYLE.font, p = o.p ?? 1; if (p <= 0) return;
  ctx.save(); ctx.font = `${o.weight || 800} ${size}px ${fam}`; const w = ctx.measureText(text).width + size * 1.1, hh = size * 1.5;
  ctx.translate(x, y); ctx.scale(back(p), back(p)); ctx.rotate(o.rot || 0);
  if (o.shadow) { ctx.fillStyle = o.shadow; rrect(-w / 2 + 7, -hh / 2 + 9, w, hh, o.radius ?? hh / 2); ctx.fill(); }
  ctx.fillStyle = o.bg || '#000'; rrect(-w / 2, -hh / 2, w, hh, o.radius ?? hh / 2); ctx.fill();
  if (o.line) { ctx.strokeStyle = o.line; ctx.lineWidth = o.lw || 5; ctx.stroke(); }
  ctx.fillStyle = o.fg || '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, 0, 2);
  ctx.restore();
}

// ---------------------------------------------------------------- icons
// Every icon is drawn in a 100x100 box centred on 0,0 from a few paths. ICON.mode decides the paint:
// 'flat' fill + outline, 'neon' glowing strokes only, 'ink' wobbly outline over a soft fill.
const ICON = { mode: 'flat', line: '#1b1b1b', lw: 6, glow: 0 };
let IC = ['#ff5a4e', '#ffd23f', '#3ec1ff', '#7ae582', '#ffffff'];   // c0 main, c1 accent, c2 cool, c3 green, c4 light
function paint(build, col, o = {}) {
  ctx.beginPath(); build();
  if (ICON.mode === 'neon') {
    ctx.save(); ctx.shadowColor = col; ctx.shadowBlur = 22; ctx.strokeStyle = col; ctx.lineWidth = (o.lw || 5);
    ctx.lineJoin = ctx.lineCap = 'round'; if (o.fillAlpha !== 0) { ctx.globalAlpha = .16; ctx.fillStyle = col; if (!o.noFill) ctx.fill(); ctx.globalAlpha = 1; } ctx.stroke(); ctx.restore(); return;
  }
  if (!o.noFill) { ctx.fillStyle = col; ctx.fill(); }
  if (o.stroke !== false && (o.lw || ICON.lw)) { ctx.strokeStyle = o.strokeCol || ICON.line; ctx.lineWidth = o.lw || ICON.lw; ctx.lineJoin = ctx.lineCap = 'round'; ctx.stroke(); }
}
const C = (x, y, r) => () => ctx.arc(x, y, r, 0, TAU);
const E = (x, y, rx, ry, rot = 0) => () => ctx.ellipse(x, y, rx, ry, rot, 0, TAU);
const R = (x, y, w, h, r = 8) => () => ctx.roundRect(x, y, w, h, r);
const PL = (pts, close = true) => () => { ctx.moveTo(...pts[0]); pts.slice(1).forEach(p => ctx.lineTo(...p)); if (close) ctx.closePath(); };
const LN = (pts, col, lw = 6) => paint(PL(pts, false), col, { noFill: true, lw, strokeCol: col, fillAlpha: 0 });

const ICONS = {
  brain() { const B = [[-28, -4, 20], [-14, -22, 22], [10, -26, 22], [30, -12, 20], [34, 10, 16], [-24, 16, 18], [0, 4, 24], [18, 16, 18]], col = '#ff9db0';
    paint(R(2, 18, 16, 26, 6), '#f08aa0'); const blob = () => B.forEach(([x, y, r]) => { ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, TAU); });
    if (ICON.mode !== 'neon' && ICON.lw) { ctx.beginPath(); blob(); ctx.strokeStyle = ICON.line; ctx.lineWidth = ICON.lw * 2; ctx.stroke(); }
    paint(blob, col, { stroke: ICON.mode === 'neon' });
    const f = tint(col, .62); LN([[-30, -8], [-18, -14], [-10, -6]], f, 4); LN([[-4, -34], [2, -20], [-6, -10]], f, 4); LN([[18, -30], [22, -16], [34, -14]], f, 4);
    LN([[-22, 14], [-8, 10], [2, 20]], f, 4); LN([[14, 4], [24, 12], [34, 6]], f, 4); },
  heart() { paint(() => { ctx.moveTo(0, 38); ctx.bezierCurveTo(-60, -4, -40, -52, 0, -22); ctx.bezierCurveTo(40, -52, 60, -4, 0, 38); }, IC[0]); },
  clock() { paint(C(0, 0, 44), IC[4]); LN([[0, 0], [0, -30]], ICON.line, 6); LN([[0, 0], [22, 10]], IC[0], 6); paint(C(0, 0, 5), ICON.line); },
  money() { paint(R(-46, -28, 92, 56, 8), IC[3]); paint(C(0, 0, 16), tint(IC[3], .75)); },
  coin() { paint(C(0, 0, 40), IC[1]); paint(C(0, 0, 26), tint(IC[1], .85)); },
  earth() { paint(C(0, 0, 44), IC[2]); paint(() => { ctx.ellipse(-12, -14, 18, 13, .4, 0, TAU); ctx.moveTo(32, 14); ctx.ellipse(14, 18, 18, 12, -.3, 0, TAU); }, IC[3], { lw: 3 }); },
  planet() { paint(C(0, 0, 32), IC[0]); paint(E(0, 0, 54, 13, -.35), 'transparent', { noFill: true, lw: 6, strokeCol: IC[1] }); },
  sun() { for (let k = 0; k < 8; k++) { const a = k / 8 * TAU; LN([[Math.cos(a) * 36, Math.sin(a) * 36], [Math.cos(a) * 50, Math.sin(a) * 50]], IC[1], 7); } paint(C(0, 0, 28), IC[1]); },
  moon() { ctx.save(); ctx.rotate(-.35); paint(() => { ctx.arc(-6, 0, 42, -1.318, 1.318, true); ctx.arc(14, 0, 42, 1.823, 4.460, false); ctx.closePath(); }, '#f6e7a6'); ctx.restore(); },
  star() { paint(PL([...Array(10)].map((_, k) => { const r = k % 2 ? 20 : 46, a = k / 10 * TAU - Math.PI / 2; return [Math.cos(a) * r, Math.sin(a) * r]; })), IC[1]); },
  fish() { paint(() => { ctx.ellipse(-6, 0, 36, 22, 0, 0, TAU); }, IC[2]); paint(PL([[26, 0], [48, -20], [48, 20]]), tint(IC[2], .8)); paint(C(-24, -5, 5), ICON.line); },
  shark() { paint(() => { ctx.moveTo(-50, 6); ctx.quadraticCurveTo(-10, -26, 40, 0); ctx.lineTo(50, -18); ctx.lineTo(46, 8); ctx.quadraticCurveTo(0, 26, -50, 6); }, '#8fa6b8'); paint(PL([[-6, -14], [6, -40], [14, -10]]), '#8fa6b8'); paint(C(-34, 0, 3.5), ICON.line); },
  tree() { paint(R(-8, 6, 16, 40, 4), '#8a5a3b'); paint(() => { ctx.arc(0, -14, 34, 0, TAU); }, IC[3]); },
  house() { paint(R(-36, -6, 72, 50, 4), IC[4]); paint(PL([[-46, -4], [0, -44], [46, -4]]), IC[0]); paint(R(-10, 16, 20, 28, 3), tint(IC[0], .7)); },
  car() { paint(R(-48, -6, 96, 30, 12), IC[0]); paint(R(-26, -28, 50, 26, 10), tint(IC[0], 1.3)); paint(C(-26, 26, 12), ICON.line); paint(C(26, 26, 12), ICON.line); },
  phone() { paint(R(-26, -46, 52, 92, 12), '#2a2a33'); paint(R(-19, -36, 38, 66, 4), IC[2]); },
  skull() { paint(() => { ctx.arc(0, -8, 36, Math.PI * .85, Math.PI * .15); ctx.lineTo(18, 34); ctx.lineTo(-18, 34); ctx.closePath(); }, '#f1ece0'); paint(C(-14, -6, 9), ICON.line); paint(C(14, -6, 9), ICON.line); },
  bolt() { paint(PL([[8, -48], [-26, 6], [-2, 6], [-10, 48], [26, -8], [2, -8]]), IC[1]); },
  drop() { paint(() => { ctx.moveTo(0, -46); ctx.bezierCurveTo(30, -6, 34, 10, 30, 18); ctx.arc(0, 18, 30, 0, Math.PI); ctx.bezierCurveTo(-34, 10, -30, -6, 0, -46); }, IC[2]); },
  fire() { paint(() => { ctx.moveTo(0, -48); ctx.bezierCurveTo(40, -10, 40, 40, 0, 44); ctx.bezierCurveTo(-40, 40, -36, 0, -12, -18); ctx.bezierCurveTo(-8, 0, 0, 0, 0, -48); }, '#ff7a2f'); paint(() => { ctx.moveTo(0, 0); ctx.bezierCurveTo(20, 16, 18, 40, 0, 42); ctx.bezierCurveTo(-18, 40, -16, 20, 0, 0); }, IC[1], { stroke: false }); },
  book() { paint(PL([[-46, -30], [0, -20], [0, 40], [-46, 30]]), IC[2]); paint(PL([[46, -30], [0, -20], [0, 40], [46, 30]]), tint(IC[2], 1.25)); },
  eye() { paint(() => { ctx.moveTo(-50, 0); ctx.quadraticCurveTo(0, -46, 50, 0); ctx.quadraticCurveTo(0, 46, -50, 0); }, IC[4]); paint(C(0, 0, 18), IC[2]); paint(C(0, 0, 8), ICON.line); },
  rocket() { paint(() => { ctx.moveTo(0, -50); ctx.quadraticCurveTo(26, -20, 18, 26); ctx.lineTo(-18, 26); ctx.quadraticCurveTo(-26, -20, 0, -50); }, IC[4]); paint(PL([[-18, 6], [-34, 34], [-16, 26]]), IC[0]); paint(PL([[18, 6], [34, 34], [16, 26]]), IC[0]); paint(C(0, -12, 9), IC[2]); paint(PL([[-10, 30], [0, 52], [10, 30]]), '#ff7a2f', { stroke: false }); },
  question() { ctx.save(); ctx.font = `900 96px ${STYLE.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; if (ICON.mode === 'neon') { ctx.shadowColor = IC[1]; ctx.shadowBlur = 22; } ctx.lineWidth = ICON.lw * 1.6; ctx.strokeStyle = ICON.line; if (ICON.mode !== 'neon') ctx.strokeText('?', 0, 4); ctx.fillStyle = IC[1]; ctx.fillText('?', 0, 4); ctx.restore(); },
  bone() { paint(() => { ctx.roundRect(-34, -9, 68, 18, 9); ctx.moveTo(-30, -12); ctx.arc(-38, -10, 12, 0, TAU); ctx.moveTo(-30, 12); ctx.arc(-38, 10, 12, 0, TAU); ctx.moveTo(46, -10); ctx.arc(38, -10, 12, 0, TAU); ctx.moveTo(46, 10); ctx.arc(38, 10, 12, 0, TAU); }, '#f1ece0'); },
  apple() { paint(() => { ctx.moveTo(0, -22); ctx.bezierCurveTo(40, -44, 52, 20, 18, 40); ctx.quadraticCurveTo(0, 46, -18, 40); ctx.bezierCurveTo(-52, 20, -40, -44, 0, -22); }, IC[0]); paint(E(12, -38, 12, 6, -.5), IC[3]); },
  bed() { paint(R(-48, -4, 96, 30, 6), IC[2]); paint(R(-44, -16, 30, 16, 8), IC[4]); LN([[-48, 26], [-48, 40]], ICON.line, 7); LN([[48, 26], [48, 40]], ICON.line, 7); },
  dna() { const pt = (k, s) => [Math.sin(k * .55) * 26 * s, -46 + k * 5.75]; for (let k = 1; k < 16; k += 2) { const a = pt(k, 1), b = pt(k, -1); LN([a, b], k % 4 === 1 ? IC[1] : IC[3], 5); } LN([...Array(17)].map((_, k) => pt(k, 1)), IC[0], 9); LN([...Array(17)].map((_, k) => pt(k, -1)), IC[2], 9); },
  virus() { for (let k = 0; k < 8; k++) { const a = k / 8 * TAU; LN([[Math.cos(a) * 30, Math.sin(a) * 30], [Math.cos(a) * 46, Math.sin(a) * 46]], IC[3], 6); paint(C(Math.cos(a) * 48, Math.sin(a) * 48, 6), IC[3]); } paint(C(0, 0, 32), IC[3]); },
  mountain() { paint(PL([[-50, 40], [-12, -36], [14, 4], [26, -14], [52, 40]]), '#8c9bab'); paint(PL([[-22, -16], [-12, -36], [-2, -16]]), IC[4], { lw: 3 }); },
  gem() { paint(PL([[-40, -14], [-22, -36], [22, -36], [40, -14], [0, 42]]), IC[2]); LN([[-40, -14], [40, -14]], ICON.line, 4); },
  crown() { paint(PL([[-44, 30], [-44, -22], [-22, 4], [0, -34], [22, 4], [44, -22], [44, 30]]), IC[1]); },
  ghost() { paint(() => { ctx.moveTo(-36, 40); ctx.lineTo(-36, -6); ctx.arc(0, -6, 36, Math.PI, 0); ctx.lineTo(36, 40); ctx.lineTo(18, 28); ctx.lineTo(0, 40); ctx.lineTo(-18, 28); ctx.closePath(); }, IC[4]); paint(E(-12, -8, 6, 9), ICON.line); paint(E(12, -8, 6, 9), ICON.line); },
  bug() { for (const s of [-1, 1]) for (let k = -1; k <= 1; k++) LN([[s * 20, k * 14], [s * 44, k * 20 - 6]], ICON.line, 5); paint(E(0, 6, 26, 32), IC[0]); paint(C(0, -30, 16), ICON.line); },
  cat() { paint(PL([[-34, -16], [-30, -48], [-10, -30]]), '#f2a65a'); paint(PL([[34, -16], [30, -48], [10, -30]]), '#f2a65a'); paint(E(0, 0, 40, 34), '#f2a65a'); paint(C(-14, -4, 5), ICON.line); paint(C(14, -4, 5), ICON.line); },
  dog() { paint(E(-36, -6, 12, 26, .3), '#8a5a3b'); paint(E(36, -6, 12, 26, -.3), '#8a5a3b'); paint(E(0, 0, 34, 36), '#d9a066'); paint(E(0, 14, 10, 7), ICON.line); paint(C(-13, -8, 5), ICON.line); paint(C(13, -8, 5), ICON.line); },
  bird() { paint(PL([[-30, 4], [-54, -8], [-50, 20]]), tint(IC[2], .8)); paint(E(-6, 10, 34, 24, -.15), IC[2]); paint(C(24, -14, 18), IC[2]); paint(PL([[40, -20], [56, -12], [40, -6]]), IC[1]); paint(E(-10, 10, 20, 11, -.5), tint(IC[2], .8)); paint(C(28, -18, 4.5), ICON.line); },
  atom() { for (const r of [0, 1.05, -1.05]) paint(E(0, 0, 48, 16, r), 'transparent', { noFill: true, lw: 5, strokeCol: IC[2] }); paint(C(0, 0, 10), IC[0]); },
  magnet() { paint(() => { ctx.arc(0, 0, 40, Math.PI, 0); ctx.lineTo(40, 40); ctx.lineTo(18, 40); ctx.lineTo(18, 0); ctx.arc(0, 0, 18, 0, Math.PI, true); ctx.lineTo(-18, 40); ctx.lineTo(-40, 40); ctx.closePath(); }, IC[0]); paint(R(-40, 26, 22, 14, 2), IC[4]); paint(R(18, 26, 22, 14, 2), IC[4]); },
  trophy() { paint(() => { ctx.moveTo(-30, -40); ctx.lineTo(30, -40); ctx.quadraticCurveTo(30, 10, 0, 14); ctx.quadraticCurveTo(-30, 10, -30, -40); }, IC[1]); paint(R(-6, 12, 12, 18, 2), IC[1]); paint(R(-24, 30, 48, 12, 4), tint(IC[1], .8)); },
  check() { paint(C(0, 0, 44), IC[3]); LN([[-20, 2], [-4, 18], [22, -16]], '#ffffff', 10); },
  cross() { paint(C(0, 0, 44), IC[0]); LN([[-16, -16], [16, 16]], '#ffffff', 10); LN([[16, -16], [-16, 16]], '#ffffff', 10); },
  warning() { paint(PL([[0, -46], [48, 40], [-48, 40]]), IC[1]); paint(R(-5, -16, 10, 34, 4), ICON.line, { stroke: false }); paint(C(0, 28, 6), ICON.line, { stroke: false }); },
  person() { paint(C(0, -26, 20), '#f2c39b'); paint(() => { ctx.moveTo(-32, 44); ctx.quadraticCurveTo(-32, 0, 0, 0); ctx.quadraticCurveTo(32, 0, 32, 44); ctx.closePath(); }, IC[2]); },
  food() { paint(() => { ctx.arc(0, 4, 44, 0, Math.PI); ctx.closePath(); }, IC[4]); paint(C(-14, -6, 16), IC[0]); paint(C(14, -4, 14), IC[3]); paint(C(0, -18, 12), IC[1]); },
  water() { for (let k = 0; k < 3; k++) LN([...Array(9)].map((_, i) => [-46 + i * 11.5, -20 + k * 20 + Math.sin(i * 1.2) * 7]), IC[2], 7); },
  snow() { for (let k = 0; k < 3; k++) { const a = k / 3 * Math.PI; LN([[Math.cos(a) * -44, Math.sin(a) * -44], [Math.cos(a) * 44, Math.sin(a) * 44]], IC[2], 7); } },
  map() { paint(PL([[-46, -32], [-16, -42], [16, -32], [46, -42], [46, 34], [16, 44], [-16, 34], [-46, 44]]), '#f2e3b3'); LN([[-30, 20], [-6, -8], [14, 10], [30, -20]], IC[0], 5); },
  lock() { paint(() => ctx.arc(0, -14, 22, Math.PI, 0), 'transparent', { noFill: true, lw: 9, strokeCol: '#9aa3ad' }); paint(R(-34, -14, 68, 56, 10), IC[1]); paint(C(0, 10, 7), ICON.line); },
  gift() { paint(R(-40, -10, 80, 52, 6), IC[0]); paint(R(-46, -26, 92, 18, 5), tint(IC[0], 1.2)); paint(R(-7, -26, 14, 68, 2), IC[1]); },
  hourglass() { paint(PL([[-30, -44], [30, -44], [4, 0], [30, 44], [-30, 44], [-4, 0]]), IC[4]); paint(PL([[-16, 30], [16, 30], [22, 40], [-22, 40]]), IC[1], { stroke: false }); },
  chart() { paint(R(-44, 10, 22, 34, 3), IC[2]); paint(R(-11, -12, 22, 56, 3), IC[3]); paint(R(22, -40, 22, 84, 3), IC[0]); },
  cloud() { paint(() => { ctx.arc(-20, 6, 22, Math.PI * .5, Math.PI * 1.5); ctx.arc(2, -10, 28, Math.PI, 0); ctx.arc(28, 8, 20, -Math.PI * .5, Math.PI * .5); ctx.closePath(); }, IC[4]); },
  baby() { paint(C(0, 0, 40), '#f6cfa8'); paint(C(-14, -4, 5), ICON.line); paint(C(14, -4, 5), ICON.line); paint(() => ctx.arc(0, 10, 10, .1, Math.PI - .1), 'transparent', { noFill: true, lw: 4 }); paint(C(0, -40, 7), '#f6cfa8'); },
  muscle() { paint(R(-30, -5, 60, 10, 4), '#9aa3ad'); for (const s of [-1, 1]) { paint(R(s * 36 - 9, -30, 18, 60, 5), '#3d4452'); paint(R(s * 50 - 6, -20, 12, 40, 4), '#3d4452'); } },
  tooth() { paint(() => { ctx.moveTo(-36, -10); ctx.quadraticCurveTo(-40, -46, -12, -40); ctx.quadraticCurveTo(0, -34, 12, -40); ctx.quadraticCurveTo(40, -46, 36, -10); ctx.lineTo(28, 32); ctx.quadraticCurveTo(24, 46, 16, 38); ctx.lineTo(8, 10); ctx.quadraticCurveTo(0, 6, -8, 10); ctx.lineTo(-16, 38); ctx.quadraticCurveTo(-24, 46, -28, 32); ctx.closePath(); }, IC[4]); LN([[-18, -28], [-8, -32]], tint('#ffffff', .8), 4); },
  lungs() { paint(E(-22, 6, 20, 36, .1), '#ff8fa3'); paint(E(22, 6, 20, 36, -.1), '#ff8fa3'); LN([[0, -46], [0, -20], [-12, -8]], ICON.line, 5); LN([[0, -20], [12, -8]], ICON.line, 5); },
  bacteria() { paint(R(-40, -16, 80, 32, 16), IC[3]); for (let k = 0; k < 4; k++) paint(C(-24 + k * 16, 0, 4), tint(IC[3], .7), { stroke: false }); },
  volcano() { paint(PL([[-50, 44], [-14, -26], [14, -26], [50, 44]]), '#7b5b45'); paint(PL([[-14, -26], [0, -10], [14, -26], [6, -50], [-4, -40]]), '#ff7a2f', { stroke: false }); },
  ship() { paint(PL([[-50, 6], [50, 6], [34, 34], [-34, 34]]), IC[0]); paint(R(-6, -44, 6, 50, 2), ICON.line, { stroke: false }); paint(PL([[0, -42], [38, -4], [0, -4]]), IC[4]); },
  sword() { paint(PL([[-4, -50], [4, -50], [6, 18], [-6, 18]]), '#c9d3dd'); paint(R(-22, 14, 44, 8, 3), IC[1]); paint(R(-5, 22, 10, 22, 3), '#8a5a3b'); },
  castle() { paint(R(-44, -10, 88, 54, 2), '#a8a29a'); for (let k = 0; k < 5; k++) paint(R(-44 + k * 20, -24, 10, 16, 1), '#a8a29a'); paint(R(-10, 14, 20, 30, 10), ICON.line, { stroke: false }); },
};
const ICON_ALIASES = { world: 'earth', globe: 'earth', cash: 'money', dollar: 'money', time: 'clock', light: 'bolt', electricity: 'bolt', energy: 'bolt',
  ocean: 'water', sea: 'water', wave: 'water', sleep: 'bed', night: 'moon', space: 'planet', heat: 'fire', flame: 'fire', blood: 'drop', rain: 'drop',
  animal: 'dog', pet: 'cat', idea: 'bolt', danger: 'warning', death: 'skull', ice: 'snow', cold: 'snow', body: 'person', human: 'person', people: 'person',
  plant: 'tree', forest: 'tree', home: 'house', city: 'house', building: 'house', science: 'atom', gene: 'dna', germ: 'virus', disease: 'virus',
  study: 'book', learn: 'book', win: 'trophy', yes: 'check', no: 'cross', wrong: 'cross', right: 'check', secret: 'lock', treasure: 'gem', king: 'crown',
  growth: 'chart', data: 'chart', stats: 'chart', weather: 'cloud', sky: 'cloud', strength: 'muscle', arm: 'muscle', muscledumbbell: 'muscle', dumbbell: 'muscle', gym: 'muscle', exercise: 'muscle', workout: 'muscle', breath: 'lungs', eat: 'food', meal: 'food' };
// an icon is a name from ICONS (or an alias), or one emoji when nothing on the list shows the thing
const EMOJI_RE = /\p{Extended_Pictographic}/u;
const isEmoji = n => EMOJI_RE.test(String(n || ''));
function iconKey(name) { const s = String(name || '').trim(); return isEmoji(s) ? s : s.toLowerCase().replace(/[^a-z]/g, ''); }
function knownIcon(name) { const k = iconKey(name); return isEmoji(k) || !!(ICONS[k] || ICONS[ICON_ALIASES[k]]); }
// Google's Noto emoji (SIL Open Font License, vendor/LICENSE-noto-emoji.txt), never the system's own emoji
const EMOJI_FONT = '"FlowX Noto Emoji"';
const EMOJI_FACE = typeof FontFace !== 'undefined' ? new FontFace('FlowX Noto Emoji', 'url(vendor/NotoEmoji.ttf)') : null;
const EMOJI_READY = EMOJI_FACE ? EMOJI_FACE.load().then(f => { document.fonts.add(f); return true; }).catch(e => { console.log('emoji font failed', e); return true; }) : Promise.resolve(true);
function emojiIcon(e) { return () => { ctx.save(); ctx.font = `88px ${EMOJI_FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(e, 0, 6); ctx.restore(); }; }
function drawIcon(name, x, y, size, o = {}) {
  name = iconKey(name) || 'question';
  const fn = isEmoji(name) ? emojiIcon(name) : (ICONS[name] || ICONS[ICON_ALIASES[name]] || ICONS.question);
  ctx.save(); ctx.translate(x, y); ctx.rotate(o.rot || 0); const k = size / 100; ctx.scale(k * (o.sx || 1), k * (o.sy || 1)); ctx.globalAlpha *= o.alpha ?? 1;
  if (o.shadow) { ctx.save(); ctx.translate(6, 8); if (isEmoji(name)) ctx.filter = 'brightness(0)'; const m = ICON.mode, lc = ICON.line; ctx.globalAlpha *= .25; ICON.line = '#000'; const ic = IC; IC = IC.map(() => '#000'); try { fn(); } finally { IC = ic; ICON.line = lc; ICON.mode = m; } ctx.restore(); }
  fn(); ctx.restore();
}
// blocky icon: draw it small, then blow it up with no smoothing (for the block-world style)
const pixCanvas = document.createElement('canvas'); pixCanvas.width = pixCanvas.height = 40;
function drawIconPixel(name, x, y, size) {
  const main = ctx, p = pixCanvas.getContext('2d'); p.clearRect(0, 0, 40, 40); ctx = p;
  const lw = ICON.lw; ICON.lw = 0; drawIcon(name, 20, 20, 36); ICON.lw = lw; ctx = main;
  ctx.save(); ctx.imageSmoothingEnabled = false; ctx.drawImage(pixCanvas, x - size / 2, y - size / 2, size, size); ctx.restore();
}

// ---------------------------------------------------------------- characters
// One rig, four builds. (x, y) is where the feet touch the ground. Mood changes brows, eyes and mouth;
// talk opens the mouth with the narration; blinks and the idle bob come from time.
function drawChar(x, y, sc, o = {}) {
  const t = o.t || 0, seed = o.seed || 1, mood = o.mood || 'happy', shape = o.shape || 'blob';
  const line = o.line ?? '#1b1b1b', lw = o.lw ?? 7, body = o.body || '#3ec1ff', skin = o.skin || '#f2c39b';
  const bob = Math.sin(t * TAU * .9 + seed) * 6 * (o.still ? 0 : 1), m = o.talk || 0;
  const blinkPh = (t + hash2(seed, 3) * 3) % 3.3, blink = blinkPh < .12 ? .1 : 1;
  const squash = 1 + (o.squash || 0);
  ctx.save(); ctx.translate(x, y); ctx.scale(sc * (o.facing || 1) / squash, sc * squash);
  ctx.lineJoin = ctx.lineCap = 'round';
  const st = () => { if (lw) { ctx.strokeStyle = line; ctx.lineWidth = lw; ctx.stroke(); } };
  const shade = 'rgba(0,0,0,.18)';
  // ground shadow
  ctx.fillStyle = 'rgba(0,0,0,.18)'; ctx.beginPath(); ctx.ellipse(0, 4, 95, 18, 0, 0, TAU); ctx.fill();
  const arm = (sx, sy, ang, len = 95) => {
    const ex = sx + Math.cos(ang) * len, ey = sy + Math.sin(ang) * len;
    ctx.strokeStyle = line || tint(body, .6); ctx.lineWidth = 30; ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.stroke();
    ctx.strokeStyle = shape === 'bean' ? tint(body, .9) : body; ctx.lineWidth = 30 - lw * 2; ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.stroke();
    ctx.fillStyle = skin; ctx.beginPath(); ctx.arc(ex, ey, 19, 0, TAU); ctx.fill(); st();
  };
  const wave = Math.sin(t * 9) * .35;
  const armL = { wave: -2.2 + wave, point: -0.35, up: -2.3, shrug: -2.6, none: 2.0, cheer: -2.0 }[o.arm || 'none'] ?? 2.0;
  const armR = { cheer: -1.1, shrug: -.55, up: -.85 }[o.arm] ?? 1.15;
  if (shape === 'stick') {
    ctx.translate(0, bob);
    ctx.strokeStyle = line; ctx.lineWidth = 12;
    ctx.beginPath(); ctx.moveTo(-40, 0); ctx.lineTo(0, -150); ctx.lineTo(40, 0); ctx.moveTo(0, -150); ctx.lineTo(0, -290);
    const a1 = armL, a2 = armR; ctx.moveTo(0, -260); ctx.lineTo(Math.cos(a1 + Math.PI) * -100, -260 + Math.sin(a1 + Math.PI) * -100);
    ctx.moveTo(0, -260); ctx.lineTo(Math.cos(a2) * 100, -260 + Math.sin(a2) * 100); ctx.stroke();
    ctx.fillStyle = o.head || '#fff'; ctx.beginPath(); ctx.arc(0, -350, 66, 0, TAU); ctx.fill(); ctx.stroke();
    face(0, -350, 1);
    ctx.restore(); return;
  }
  ctx.translate(0, bob);
  if (shape === 'block') {
    // legs, body, arms, square head
    ctx.fillStyle = tint(body, .55); ctx.fillRect(-56, -120, 50, 120); ctx.fillRect(6, -120, 50, 120);
    ctx.fillStyle = body; ctx.fillRect(-70, -290, 140, 175);
    ctx.fillStyle = shade; ctx.fillRect(30, -290, 40, 175);
    const ar = (sx, ang) => { ctx.save(); ctx.translate(sx, -280); ctx.rotate(ang - Math.PI / 2); ctx.fillStyle = body; ctx.fillRect(-22, 0, 44, 130); ctx.fillStyle = skin; ctx.fillRect(-22, 100, 44, 34); ctx.restore(); };
    ar(-92, armL + Math.PI); ar(92, armR);
    ctx.fillStyle = skin; ctx.fillRect(-85, -460, 170, 170);
    ctx.fillStyle = shade; ctx.fillRect(45, -460, 40, 170);
    ctx.fillStyle = o.hair || '#5a3a22'; ctx.fillRect(-85, -460, 170, 42); ctx.fillRect(-85, -418, 22, 40);
    // pixel face
    const eh = 26 * blink;
    ctx.fillStyle = '#fff'; ctx.fillRect(-58, -392, 40, 26); ctx.fillRect(18, -392, 40, 26);
    ctx.fillStyle = '#3b2a6b'; ctx.fillRect(-38, -392 + (26 - eh), 20, eh); ctx.fillRect(18, -392 + (26 - eh), 20, eh);
    const mo = mood === 'shocked' || mood === 'scared' ? 30 : 12 + m * 22;
    ctx.fillStyle = '#7a3b2e'; ctx.fillRect(-30, -340, 60, mo);
    if (mood === 'happy' || mood === 'cool') { ctx.fillRect(-42, -352, 14, 14); ctx.fillRect(28, -352, 14, 14); }
    ctx.restore(); return;
  }
  // blob / bean / round bodies
  if (shape === 'bean') {
    const bh = 360;
    arm(-70, -bh * .5, armL + Math.PI * 0, 100);
    ctx.fillStyle = body; ctx.beginPath(); ctx.roundRect(-100, -bh, 200, bh, [100, 100, 60, 60]); ctx.fill(); st();
    ctx.save(); ctx.clip(); ctx.fillStyle = shade; ctx.fillRect(50, -bh, 60, bh); ctx.restore();
    arm(80, -bh * .5, armR, 90);
    ctx.fillStyle = tint(body, .7); ctx.beginPath(); ctx.roundRect(-70, -16, 52, 22, 10); ctx.roundRect(18, -16, 52, 22, 10); ctx.fill();
    face(0, -bh + 120, 1.05);
    ctx.restore(); return;
  }
  // blob: legs, round body, head
  ctx.fillStyle = tint(body, .5); ctx.beginPath(); ctx.roundRect(-55, -80, 42, 82, 18); ctx.roundRect(13, -80, 42, 82, 18); ctx.fill(); st();
  arm(-78, -200, armL, 100);
  ctx.fillStyle = body; ctx.beginPath(); ctx.ellipse(0, -150, 95, 100, 0, 0, TAU); ctx.fill(); st();
  ctx.save(); ctx.beginPath(); ctx.ellipse(0, -150, 95, 100, 0, 0, TAU); ctx.clip(); ctx.fillStyle = shade; ctx.beginPath(); ctx.ellipse(70, -130, 70, 110, 0, 0, TAU); ctx.fill(); ctx.restore();
  arm(78, -200, armR, 100);
  ctx.fillStyle = skin; ctx.beginPath(); ctx.arc(0, -340, 108, 0, TAU); ctx.fill(); st();
  ctx.save(); ctx.beginPath(); ctx.arc(0, -340, 108, 0, TAU); ctx.clip(); ctx.fillStyle = 'rgba(120,60,30,.12)'; ctx.beginPath(); ctx.arc(46, -320, 100, 0, TAU); ctx.fill(); ctx.restore();
  if (o.hair !== null) { ctx.fillStyle = o.hair || '#3a2a1e'; ctx.beginPath(); ctx.arc(0, -350, 110, Math.PI * 1.05, Math.PI * 1.95); ctx.quadraticCurveTo(40, -400, -100, -365); ctx.closePath(); ctx.fill(); st(); }
  face(0, -330, 1);
  ctx.restore();

  function face(fx, fy, k) {
    const ex = 38 * k, er = 24 * k, look = o.look || 0;
    const big = mood === 'shocked' || mood === 'scared' ? 1.3 : 1;
    for (const s of [-1, 1]) {
      ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(fx + s * ex, fy - 10, er * big, er * 1.2 * big * blink, 0, 0, TAU); ctx.fill(); if (lw) { ctx.lineWidth = lw * .6; ctx.strokeStyle = line; ctx.stroke(); }
      if (blink > .5) { ctx.fillStyle = '#1b1b1b'; ctx.beginPath(); ctx.arc(fx + s * ex + look * 8 + (mood === 'thinking' ? 8 : 0), fy - 8 - (mood === 'thinking' ? 8 : 0), 11 * k, 0, TAU); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(fx + s * ex + look * 8 + 4, fy - 13, 4 * k, 0, TAU); ctx.fill(); }
      // brows
      const tilt = { angry: .45, sad: -.4, scared: -.3, thinking: s < 0 ? .2 : -.2, shocked: 0, cool: .15 }[mood] || 0;
      ctx.strokeStyle = '#1b1b1b'; ctx.lineWidth = 8 * k; ctx.beginPath();
      const by = fy - 50 * k - (big > 1 ? 14 : 0);
      ctx.moveTo(fx + s * (ex - 20), by - s * tilt * -12 * s); ctx.lineTo(fx + s * (ex + 20), by + tilt * 12); ctx.stroke();
    }
    if (mood === 'cool') { ctx.fillStyle = '#1b1b1b'; ctx.beginPath(); ctx.roundRect(fx - ex - 32, fy - 30, 64, 38, 12); ctx.roundRect(fx + ex - 32, fy - 30, 64, 38, 12); ctx.fill(); ctx.fillRect(fx - 10, fy - 22, 20, 6); }
    // mouth
    const my = fy + 42 * k; ctx.fillStyle = '#5b1f22'; ctx.strokeStyle = '#1b1b1b'; ctx.lineWidth = 6 * k;
    if (mood === 'shocked' || mood === 'scared') { ctx.beginPath(); ctx.ellipse(fx, my + 6, 18 * k, (22 + m * 10) * k, 0, 0, TAU); ctx.fill(); ctx.stroke(); }
    else if (m > .05) { ctx.beginPath(); ctx.ellipse(fx, my, 26 * k, (6 + m * 18) * k, 0, 0, TAU); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#ff7b88'; ctx.beginPath(); ctx.ellipse(fx, my + (4 + m * 9) * k, 13 * k, 5 * m * k, 0, 0, TAU); ctx.fill(); }
    else if (mood === 'sad') { ctx.beginPath(); ctx.arc(fx, my + 22, 24 * k, Math.PI * 1.2, Math.PI * 1.8); ctx.stroke(); }
    else if (mood === 'thinking' || mood === 'angry') { ctx.beginPath(); ctx.moveTo(fx - 18, my + 4); ctx.lineTo(fx + 20, my - 2); ctx.stroke(); }
    else { ctx.beginPath(); ctx.arc(fx, my - 8, 26 * k, .25 * Math.PI, .75 * Math.PI); ctx.stroke(); }
    if (mood === 'happy' || mood === 'cool') { ctx.fillStyle = 'rgba(255,110,110,.35)'; ctx.beginPath(); ctx.ellipse(fx - ex - 18, fy + 26, 18, 10, 0, 0, TAU); ctx.ellipse(fx + ex + 18, fy + 26, 18, 10, 0, 0, TAU); ctx.fill(); }
    if (mood === 'scared' || mood === 'shocked') { ctx.fillStyle = '#7fd3ff'; ctx.beginPath(); ctx.ellipse(fx + ex + 62, fy - 40 + (t * 60 % 30), 9, 14, 0, 0, TAU); ctx.fill(); }
  }
}
// speech / thought bubble with an icon inside
function bubble(x, y, r, icon, p, o = {}) {
  if (p <= 0) return; const k = back(p);
  ctx.save(); ctx.translate(x, y); ctx.scale(k, k);
  ctx.fillStyle = o.bg || '#fff'; ctx.strokeStyle = o.line || '#1b1b1b'; ctx.lineWidth = o.lw ?? 7;
  ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill(); if (o.lw !== 0) ctx.stroke();
  for (const [dx, dy, rr] of o.thought ? [[-r * .7, r * 1.05, r * .16], [-r * 1.0, r * 1.4, r * .1]] : []) { ctx.beginPath(); ctx.arc(dx, dy, rr, 0, TAU); ctx.fill(); if (o.lw !== 0) ctx.stroke(); }
  if (!o.thought) { ctx.beginPath(); ctx.moveTo(-r * .45, r * .8); ctx.lineTo(-r * .8, r * 1.35); ctx.lineTo(-r * .05, r * .95); ctx.fill(); }
  drawIcon(icon, 0, 0, r * 1.25);
  ctx.restore();
}
// count a number up while keeping its words: "400 years" -> "137 years" -> "400 years"
function countText(str, p) {
  return String(str).replace(/[\d][\d,.]*/g, m => {
    const n = parseFloat(m.replace(/,/g, '')); if (!isFinite(n)) return m;
    const dec = (m.split('.')[1] || '').length, v = n * easeOut(p);
    const s = v.toFixed(dec); return m.includes(',') ? Number(s).toLocaleString('en-US', { minimumFractionDigits: dec }) : s;
  });
}

// ---------------------------------------------------------------- generic scene layouts
// Styles draw the world; these place the actors for each kind of beat. A style can override any kind.
const A = s => s.anim || {};
const KINDS = {
  character(s, L, t, st) {
    const a = A(s), cx = 540, gy = st.groundY || 1290;
    const enter = back(prog(L, 0, .5));
    st.char(cx + (1 - enter) * 600, gy, 1.05, { t, mood: a.mood || 'happy', talk: talk(t), arm: a.icon ? 'point' : 'wave', seed: 1 });
    if (a.icon) st.bubble(790, 650, 120, a.icon, prog(L, .35, .8), t);
    if (a.label) st.tag(a.label, 540, 1360, prog(L, .5, 1));
  },
  object(s, L, t, st) {
    const a = A(s), p = prog(L, .05, .55), fl = Math.sin(t * 2.2) * 14;
    st.stage?.(540, 860, p, t);
    st.icon(a.icon, 540, 860 + fl, 480 * back(p), t, { rot: Math.sin(t * 1.6) * .05 });
    if (a.label) st.tag(a.label, 540, 1230, prog(L, .45, .9));
    if (st.host) st.char(st.hostX ?? 900, st.groundY || 1290, .55, { t, mood: a.mood || 'happy', talk: talk(t), arm: 'point', facing: -1, seed: 2 });
  },
  number(s, L, t, st) {
    const a = A(s), p = prog(L, .1, Math.min(1.6, s.end - s.start - .2));
    if (a.icon) st.icon(a.icon, 540, 640, 230 * back(prog(L, 0, .4)), t, {});
    st.number(countText(a.number || a.label || '?', p), 540, 950, prog(L, .05, .4), t);
    if (a.label && a.number) st.tag(a.label, 540, 1200, prog(L, .5, .9));
    if (st.host) st.char(st.hostX ?? 900, st.groundY || 1290, .5, { t, mood: a.mood || 'shocked', talk: talk(t), arm: 'cheer', facing: -1, seed: 2 });
  },
  compare(s, L, t, st) {
    const a = A(s), t2 = beat(s, 1, 2) - s.start;
    const p1 = prog(L, 0, .45), p2 = prog(L, t2, t2 + .45);
    st.icon(a.icon, 290, 820, 300 * back(p1), t, { rot: Math.sin(t * 2) * .05 });
    st.icon(a.icon2 || 'question', 790, 820, 300 * back(p2), t, { rot: -Math.sin(t * 2) * .05 });
    if (a.label) st.tag(a.label, 290, 1060, p1);
    if (a.label2) st.tag(a.label2, 790, 1060, p2);
    st.vs?.(540, 820, prog(L, .3, .7), t);
  },
  choice(s, L, t, st) { KINDS.compare(s, L, t, st); },
  list(s, L, t, st) {
    const items = (A(s).items || []).slice(0, 3); if (!items.length) return KINDS.object(s, L, t, st);
    items.forEach((it, k) => {
      const at = beat(s, k, items.length) - s.start, p = prog(L, at, at + .4), y = 640 + k * 260;
      st.icon(it.icon, 300, y, 170 * back(p), t, {});
      st.tag(it.label || '', 470, y, p, { align: 'left' });
    });
  },
  place(s, L, t, st) {
    const a = A(s), gy = st.groundY || 1290, walk = prog(L, 0, s.end - s.start);
    st.char(lerp(220, 640, ease(walk)), gy, .75, { t, mood: a.mood || 'happy', talk: talk(t), arm: 'none', walk: true, seed: 3 });
    const PLACE_ICON = { body: 'person', lab: 'atom', space: 'planet', ocean: 'water', city: 'house', forest: 'tree', home: 'house',
      night: 'moon', desert: 'sun', sky: 'cloud', school: 'book' };
    const ic = a.icon || PLACE_ICON[a.place] || 'star';
    st.icon(ic, 760, 760 + Math.sin(t * 2) * 12, 330 * back(prog(L, .2, .7)), t, {});
    if (a.label) st.tag(a.label, 540, 1360, prog(L, .5, 1));
  },
};

// ---------------------------------------------------------------- frame assembly
const sceneLayer = document.createElement('canvas'); sceneLayer.width = SW; sceneLayer.height = SH;
const WCY = () => ((STYLE.wide || {}).cropY ?? 400) + 540;
const WK = .9;   // wide frames show the scene a little smaller, leaving room for the headline and subtitles   // the middle of the tall page that wide frames show
function renderScene(i, t) {
  const s = SC[i]; if (!s) return;
  const L = t - s.start;
  const push = STYLE.push ? 1 + STYLE.push * clamp(L / Math.max(1, s.end - s.start + .3)) : 1;
  ctx.save();
  if (STYLE.render3d) { STYLE.render3d(t, s, L, i); if (!WIDE) STYLE.fx?.(t, s, L, i); ctx.restore(); return; }
  const PUSH = () => { if (push !== 1) { ctx.translate(540, 900); ctx.scale(push, push); ctx.translate(-540, -900); } };
  if (WIDE) {
    const k = WK, cy = WCY();
    // background: same vertical placement as the objects, stretched to the full width
    ctx.save(); ctx.translate(0, WH / 2); ctx.scale(WW / W, k); ctx.translate(0, -cy); PUSH(); STYLE.bg(t, s, L, i); ctx.restore();
    ctx.translate(WW / 2 + (DATA.shiftX || 0), WH / 2); ctx.scale(k, k); ctx.translate(-W / 2, -cy);   // shiftX: thumbnails move the scene right
    PUSH();
  } else { PUSH(); STYLE.bg(t, s, L, i); }
  const fx = WIDE ? null : STYLE.fx;   // fx decorate the Shorts headline, which wide frames don't have
  const kind = (s.anim && s.anim.kind) || 'object';
  const fn = (STYLE.kinds && STYLE.kinds[kind]) || KINDS[kind] || KINDS.object;
  fn(s, L, t, STYLE, i);
  fx?.(t, s, L, i);
  ctx.restore();
}
function draw(frame) {
  const t = frame / FPS;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.filter = 'none'; ctx.shadowBlur = 0;
  const { i, s, local } = sceneAt(t);
  renderScene(i, t);
  const TR = STYLE.transitionTime ?? .38;
  if (i > 0 && local < TR) {
    // draw the outgoing scene into a layer, then let the style's transition reveal the new one
    const main = ctx, l = sceneLayer.getContext('2d'); l.setTransform(1, 0, 0, 1, 0, 0); l.clearRect(0, 0, SW, SH);
    ctx = l; renderScene(i - 1, t); ctx = main;
    transition(STYLE.transition || 'wipe', clamp(local / TR), sceneLayer, t);
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  if (WIDE) { if (!DATA.clean) wideOverlay(t, s, local, i); return; }
  drawHeadline((s.show || ''), local, STYLE);
  (STYLE.caption && STYLE.caption.draw ? STYLE.caption.draw : drawCaption)(t, s, STYLE);
  STYLE.overlay ? STYLE.overlay(t, s, local) : defaultOverlay(t);
}
// ---------------------------------------------------------------- wide overlay
// Over the full-frame scene: the scene's headline at the top, the chapter in the corner, subtitles at the
// bottom (the word being said lights up), the channel handle and a thin progress bar.
function wideOverlay(t, s, local, i) {
  const o = OUT, st = STYLE, acc = (st.ui && st.ui.bar) || st.accent || '#FFE14D', fam = st.font;
  o.setTransform(1, 0, 0, 1, 0, 0); o.globalAlpha = 1; o.filter = 'none'; o.shadowBlur = 0;
  o.textBaseline = 'alphabetic'; o.lineJoin = 'round';
  const k = easeOut(local / .4);
  // bottom shade so white subtitles read on any scene
  const g = o.createLinearGradient(0, WH - 200, 0, WH); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.6)');
  o.fillStyle = g; o.fillRect(0, WH - 200, WW, 200);
  // long videos stay simple: no chapter pill and no headline, only subtitles, handle and progress
  // subtitles: the words split into lines; show the line being said (and the next, dimmer)
  const words = s.words || [];
  if (words.length) {
    const size = 50; o.font = `800 ${size}px ${fam}`; o.textAlign = 'left';
    const maxW = 1600, lines = []; let cur = [], cw = 0;
    for (const w of words) { const ww = o.measureText(w[0] + ' ').width; if (cw + ww > maxW && cur.length) { lines.push(cur); cur = []; cw = 0; } cur.push(w); cw += ww; }
    if (cur.length) lines.push(cur);
    let li = 0; lines.forEach((ln, n) => { if (ln[0][1] <= t) li = n; });
    const show = lines.slice(li, li + 1);
    show.forEach((ln, n) => {
      const full = ln.map(w => w[0]).join(' '), lw = o.measureText(full).width;
      let x = (WW - lw) / 2; const y = WH - 58;
      for (const [w, ws, we] of ln) {
        const ww = o.measureText(w + ' ').width;
        o.strokeStyle = 'rgba(0,0,0,.85)'; o.lineWidth = 10; o.strokeText(w, x, y);
        o.fillStyle = n > 0 ? 'rgba(255,255,255,.55)' : ws <= t && t < we + .05 ? acc : '#fff';
        o.fillText(w, x, y); x += ww;
      }
    });
  }
  // handle and progress
  o.textAlign = 'right'; o.font = `700 26px ${fam}`; o.strokeStyle = 'rgba(0,0,0,.55)'; o.lineWidth = 6; o.strokeText(DATA.handle || '', WW - 48, 82); o.fillStyle = '#fff'; o.fillText(DATA.handle || '', WW - 48, 82);
  o.fillStyle = 'rgba(255,255,255,.18)'; o.fillRect(0, WH - 7, WW, 7);
  o.fillStyle = acc; o.fillRect(0, WH - 7, WW * t / DATA.total, 7);
  o.textAlign = 'left';
}

function defaultOverlay(t) {
  const o = STYLE.ui || {};
  ctx.save(); ctx.font = `800 34px ${STYLE.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  if (o.handleStroke) { ctx.strokeStyle = o.handleStroke; ctx.lineWidth = 6; ctx.strokeText(DATA.handle || '', W / 2, 1760); }
  ctx.fillStyle = o.handle || 'rgba(255,255,255,.85)'; ctx.fillText(DATA.handle || '', W / 2, 1760);
  ctx.fillStyle = o.bar || '#FFE14D'; ctx.fillRect(0, 0, W * t / DATA.total, 12);
  ctx.restore();
}
// the old scene is `img`; p goes 0 -> 1 as the new scene takes over
function transition(kind, p, img, t) {
  const e = ease(p);
  ctx.save();
  if (kind === 'soft') { const k = 1 + e * .08; ctx.globalAlpha = 1 - e; ctx.filter = `blur(${Math.round(e * 14)}px)`;
    ctx.translate(SW / 2, SH * .45); ctx.scale(k, k); ctx.translate(-SW / 2, -SH * .45); ctx.drawImage(img, 0, 0); }
  else if (kind === 'iris') { ctx.beginPath(); ctx.rect(0, 0, SW, SH); ctx.arc(SW / 2, SH * .45, e * (WIDE ? 1200 : 1300), 0, TAU, true); ctx.clip('evenodd'); ctx.drawImage(img, 0, 0); }
  else if (kind === 'slide') { ctx.drawImage(img, -e * SW, 0); ctx.fillStyle = STYLE.accent || '#fff'; ctx.fillRect(SW - e * SW - 30, 0, 30, SH); }
  else if (kind === 'flash') { ctx.globalAlpha = 1 - e; ctx.drawImage(img, 0, 0); ctx.globalAlpha = Math.sin(p * Math.PI) * .7; ctx.fillStyle = STYLE.accent || '#fff'; ctx.fillRect(0, 0, SW, SH); }
  else if (kind === 'page') { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(SW * (1 - e) * 1.4, 0); ctx.lineTo(SW * (1 - e) * 1.4 - 400, SH); ctx.lineTo(0, SH); ctx.closePath(); ctx.clip(); ctx.drawImage(img, 0, 0);
    ctx.restore(); ctx.save(); ctx.strokeStyle = 'rgba(0,0,0,.25)'; ctx.lineWidth = 24; ctx.beginPath(); ctx.moveTo(SW * (1 - e) * 1.4, 0); ctx.lineTo(SW * (1 - e) * 1.4 - 400, SH); ctx.stroke(); }
  else if (kind === 'blocks') { const n = WIDE ? 16 : 9, m = WIDE ? 9 : 16, cw = SW / n, ch = SH / m; for (let y = 0; y < m; y++) for (let x = 0; x < n; x++) { const d = (x + y) / (n + m) * .6; if (p < d + .4 * hash2(x, y)) ctx.drawImage(img, x * cw, y * ch, cw, ch, x * cw, y * ch, cw, ch); } }
  else if (kind === 'glitch') { const r = rng(Math.floor(t * 60)); ctx.globalAlpha = 1 - e; for (let k = 0; k < 14; k++) { const y = r() * SH, h = 30 + r() * 140, dx = (r() - .5) * 160 * (1 - e); ctx.drawImage(img, 0, y, SW, h, dx, y, SW, h); } ctx.globalAlpha = (1 - e) * .8; ctx.drawImage(img, 0, 0); }
  else { ctx.beginPath(); ctx.rect(0, SH * e, SW, SH); ctx.clip(); ctx.drawImage(img, 0, 0); ctx.restore(); ctx.save(); ctx.fillStyle = STYLE.accent || '#fff'; ctx.fillRect(0, SH * e - 18, SW, 18); }
  ctx.restore();
}

// shared helpers styles reuse
function sky(top, bottom) { const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, top); g.addColorStop(1, bottom); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); }
function glow(x, y, r, col, a) { const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, rgba(col, a)); g.addColorStop(1, rgba(col, 0)); ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2); }
function grain(t, a = .06, seed = 0) { const r = rng(Math.floor(t * 12) + seed); ctx.fillStyle = `rgba(0,0,0,${a})`; for (let k = 0; k < 2500; k++) ctx.fillRect(r() * W, r() * H, 2, 2); ctx.fillStyle = `rgba(255,255,255,${a})`; for (let k = 0; k < 1500; k++) ctx.fillRect(r() * W, r() * H, 2, 2); }
function vignette(a = .5) { const g = ctx.createRadialGradient(W / 2, H / 2, W * .4, W / 2, H / 2, H * .75); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, `rgba(0,0,0,${a})`); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); }
const PLACE_SKY = { city: ['#7cc6ff', '#dff3ff'], ocean: ['#0a4f7a', '#062a44'], space: ['#05030f', '#1a1240'], forest: ['#9fe2a8', '#e9fbe1'], home: ['#ffe9c9', '#fff6e8'],
  lab: ['#d7f1ff', '#f3fbff'], desert: ['#ffcf7a', '#ffeccb'], night: ['#0b1438', '#33276b'], sky: ['#6fc3ff', '#d9f1ff'], body: ['#ffb3b8', '#ffe1e1'], school: ['#fff0b3', '#fffbe6'] };

// ---------------------------------------------------------------- style base
// A style file calls defineStyle({...}) with only what makes it different.
function defineStyle(o) {
  const base = {
    font: '"Arial Black", Arial, sans-serif', accent: '#FFE14D', groundY: 1290,
    charLook: { shape: 'blob', body: '#3ec1ff', skin: '#f2c39b', line: '#1b1b1b', lw: 7 },
    char(x, y, sc, opt) { drawChar(x, y, sc, Object.assign({}, this.charLook, opt)); },
    icon(name, x, y, size, t, opt = {}) { if (size > 1) drawIcon(name, x, y, size, opt); },
    tag(text, x, y, p, opt = {}) { pill(String(text).toUpperCase(), opt.align === 'left' ? x + 220 : x, y, Object.assign({ p, bg: '#111', fg: '#fff' }, this.tagLook, opt)); },
    bubble(x, y, r, icon, p, t) { bubble(x, y, r, icon, p, this.bubbleLook || {}); },
    number(text, x, y, p, t) {
      const n = this.numberLook || {}; ctx.save(); ctx.translate(x, y); const k = back(p); ctx.scale(k, k);
      const size = fitFont(text, n.font || this.font, 900, n.size || 210, W - 140);
      ctx.font = `900 ${size}px ${n.font || this.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      if (n.glow) { ctx.shadowColor = n.glow; ctx.shadowBlur = 40; }
      if (n.stroke) { ctx.strokeStyle = n.stroke; ctx.lineWidth = n.strokeW || 16; ctx.lineJoin = 'round'; ctx.strokeText(text, 0, 0); }
      ctx.fillStyle = n.fill || '#fff'; ctx.fillText(text, 0, 0); ctx.restore();
    },
    vs(x, y, p, t) { if (p <= 0) return; pill('VS', x, y, { p, size: 54, bg: this.accent, fg: '#111' }); },
  };
  window.STYLE = Object.assign(base, o);
  if (o.palette) IC = o.palette;
  Object.assign(ICON, o.iconLook || {});
}

window.draw = draw; window.FRAMES = FRAMES; window.FPS = FPS;
window.CUES = SC.slice(1).map(s => s.start);
window.READY = Promise.all([document.fonts ? document.fonts.ready : null, EMOJI_READY]).then(() => true);

if (!new URLSearchParams(location.search).has('render')) {
  const start = performance.now();
  const loop = () => { draw(Math.floor((performance.now() - start) / 1000 * FPS) % FRAMES); requestAnimationFrame(loop); };
  window.addEventListener('load', loop);
}
