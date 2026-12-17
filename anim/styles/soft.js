// Soft 3D: a clean studio look. Objects are lit and extruded like soft clay/plastic, sit on rounded
// pedestals with contact shadows, a minimal rounded host, a slow camera push and soft blur cuts.
// One file, five colour themes (style ids softsky, softpeach, softmint, softlilac, softnight).
const THEMES = {
  softsky:   { wall: ['#eef5ff', '#d6e6ff'], floor: '#c9dcfb', ink: '#1f2a44', accent: '#3b82f6', body: '#5b9dff', ic: ['#ff7a6b', '#ffc24b', '#4f8dff', '#34c38f', '#ffffff'] },
  softpeach: { wall: ['#fff3ec', '#ffe0d2'], floor: '#f9cdb9', ink: '#3a2a26', accent: '#ff6b4a', body: '#ff8a65', ic: ['#ff6b4a', '#ffc24b', '#5aa9e6', '#5cc98f', '#ffffff'] },
  softmint:  { wall: ['#effbf6', '#d3f2e5'], floor: '#bfe8d6', ink: '#173b30', accent: '#0fa37a', body: '#25c296', ic: ['#ff7f6e', '#ffcb52', '#4aa3ff', '#1fbf8f', '#ffffff'] },
  softlilac: { wall: ['#f5f0ff', '#e4dbff'], floor: '#d6c9fb', ink: '#2a2245', accent: '#7c5cff', body: '#9b7bff', ic: ['#ff7aa2', '#ffc24b', '#7c8cff', '#3cc7a0', '#ffffff'] },
  softnight: { wall: ['#272c45', '#161a2b'], floor: '#1f2438', ink: '#f2f4fb', accent: '#ffb547', body: '#6c7cff', ic: ['#ff7a6b', '#ffc24b', '#62a8ff', '#3fd69b', '#ffffff'], dark: true },
};
const TH = THEMES[(DATA.style || '').replace(/[^a-z]/g, '')] || THEMES.softsky;
const FONT = '"Avenir Next", "Helvetica Neue", Helvetica, Arial, sans-serif';
const SHADOW = TH.dark ? 'rgba(0,0,0,.45)' : 'rgba(40,50,90,.18)';

// ---- 3D object renderer: flat icon -> lit face + extruded side, cached per icon
const CACHE = {};
function solid(name) {
  if (CACHE[name]) return CACHE[name];
  const S = 360, mk = () => { const c = document.createElement('canvas'); c.width = c.height = S; return c; };
  const flat = mk(), main = ctx; ctx = flat.getContext('2d');
  drawIcon(name, S / 2, S / 2, S * .8); ctx = main;
  // lit face: soft light from top-left, a gloss highlight, darker toward bottom-right
  const face = mk(), f = face.getContext('2d'); f.drawImage(flat, 0, 0); f.globalCompositeOperation = 'source-atop';
  let g = f.createLinearGradient(0, 0, S, S); g.addColorStop(0, 'rgba(255,255,255,.38)'); g.addColorStop(.45, 'rgba(255,255,255,0)'); g.addColorStop(1, 'rgba(10,20,60,.28)');
  f.fillStyle = g; f.fillRect(0, 0, S, S);
  g = f.createRadialGradient(S * .36, S * .3, 0, S * .36, S * .3, S * .22); g.addColorStop(0, 'rgba(255,255,255,.55)'); g.addColorStop(1, 'rgba(255,255,255,0)');
  f.fillStyle = g; f.fillRect(0, 0, S, S);
  // side: the same silhouette, darker, stacked under the face for thickness
  const side = mk(), sd = side.getContext('2d'); sd.filter = 'brightness(.62) saturate(1.1)'; sd.drawImage(flat, 0, 0);
  return (CACHE[name] = { face, side, S });
}
function obj3d(name, x, y, size, o = {}) {
  name = knownIcon(name) ? iconKey(name) : 'star';
  const { face, side, S } = solid(name), k = size / (S * .8), d = Math.max(4, size * .055);
  // contact shadow on the floor/pedestal
  const sy = o.floorY ?? y + size * .58;
  ctx.save(); const g = ctx.createRadialGradient(x, sy, 0, x, sy, size * .55); g.addColorStop(0, SHADOW); g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.translate(x, sy); ctx.scale(1, .22); ctx.translate(-x, -sy); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, sy, size * .55, 0, TAU); ctx.fill(); ctx.restore();
  ctx.save(); ctx.translate(x, y); ctx.rotate(o.rot || 0); ctx.scale(k, k);
  for (let i = d / k; i > 0; i -= 2) ctx.drawImage(side, -S / 2 + i * .35, -S / 2 + i);
  ctx.drawImage(face, -S / 2, -S / 2);
  ctx.restore();
}

// ---- soft shapes
function sphere(x, y, r, col, a = 1) {
  ctx.save(); ctx.globalAlpha = a; const g = ctx.createRadialGradient(x - r * .35, y - r * .4, r * .1, x, y, r);
  g.addColorStop(0, tint(col, 1.35)); g.addColorStop(.7, col); g.addColorStop(1, tint(col, .78));
  ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); ctx.restore();
}
function capsule(x, y, w, h, col) {
  const g = ctx.createLinearGradient(x, y, x + w, y + h); g.addColorStop(0, tint(col, 1.25)); g.addColorStop(.55, col); g.addColorStop(1, tint(col, .75));
  ctx.fillStyle = g; ctx.beginPath(); ctx.roundRect(x, y, w, h, Math.min(w, h) / 2); ctx.fill();
}
function pedestal(x, y, r, p) {
  if (p <= 0) return; const e = easeOut(p), rr = r * e, h = 70 * e, top = TH.dark ? '#323856' : '#ffffff', sideC = TH.dark ? '#262b44' : tint(TH.floor, .97);
  ctx.save(); ctx.fillStyle = SHADOW; ctx.filter = 'blur(18px)'; ctx.beginPath(); ctx.ellipse(x, y + h + 10, rr * 1.05, rr * .26, 0, 0, TAU); ctx.fill(); ctx.restore();
  const g = ctx.createLinearGradient(x - rr, 0, x + rr, 0); g.addColorStop(0, tint(sideC.startsWith('#') ? sideC : '#dddddd', 1.05)); g.addColorStop(1, tint(sideC.startsWith('#') ? sideC : '#dddddd', .85));
  ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(x, y + h, rr, rr * .25, 0, 0, Math.PI); ctx.lineTo(x - rr, y); ctx.ellipse(x, y, rr, rr * .25, 0, Math.PI, 0, true); ctx.closePath(); ctx.fill();
  ctx.fillStyle = top; ctx.beginPath(); ctx.ellipse(x, y, rr, rr * .25, 0, 0, TAU); ctx.fill();
}
function softCard(x, y, w, h, r = 28) {
  ctx.save(); ctx.shadowColor = SHADOW; ctx.shadowBlur = 36; ctx.shadowOffsetY = 12;
  ctx.fillStyle = TH.dark ? '#2b3150' : '#ffffff'; ctx.beginPath(); ctx.roundRect(x, y, w, h, r); ctx.fill(); ctx.restore();
}

// ---- the host: a rounded figure, no outlines, minimal face
function host(x, y, sc, o) {
  const t = o.t || 0, mood = o.mood || 'happy', m = o.talk || 0, bob = Math.sin(t * TAU * .7 + (o.seed || 0)) * 5;
  const blink = ((t + (o.seed || 0) * .7) % 3.4) < .11 ? .12 : 1;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc * (o.facing || 1), sc);
  // floor shadow
  const g0 = ctx.createRadialGradient(0, 0, 0, 0, 0, 120); g0.addColorStop(0, SHADOW); g0.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.save(); ctx.scale(1, .22); ctx.fillStyle = g0; ctx.beginPath(); ctx.arc(0, 0, 120, 0, TAU); ctx.fill(); ctx.restore();
  ctx.translate(0, bob);
  const body = TH.body, limb = tint(body, .82), skin = TH.dark ? '#f4d6c0' : '#f7d9c4';
  capsule(-62, -100, 46, 104, tint(body, .6)); capsule(16, -100, 46, 104, tint(body, .6));      // legs
  const armAng = { wave: -2.3 + Math.sin(t * 8) * .3, point: -.25, cheer: -2.4, none: 1.35 }[o.arm || 'none'] ?? 1.35;
  const arm = (sx, a) => { ctx.save(); ctx.translate(sx, -235); ctx.rotate(a - Math.PI / 2); capsule(-20, -10, 40, 125, limb); sphere(0, 118, 22, skin); ctx.restore(); };
  arm(-88, Math.PI - 1.35);                                                                        // back arm rests
  capsule(-95, -300, 190, 230, body);                                                              // torso
  arm(88, armAng);                                                                                 // front arm acts
  sphere(0, -385, 98, skin);                                                                       // head
  // face
  const ey = -395, eh = 15 * blink * (mood === 'shocked' ? 1.35 : 1);
  ctx.fillStyle = '#26283a';
  for (const s of [-1, 1]) { ctx.beginPath(); ctx.ellipse(s * 34 + (mood === 'thinking' ? 8 : 0), ey, 10, eh, 0, 0, TAU); ctx.fill(); }
  if (blink > .5) { ctx.fillStyle = 'rgba(255,255,255,.9)'; for (const s of [-1, 1]) { ctx.beginPath(); ctx.arc(s * 34 + 3, ey - 5, 3.5, 0, TAU); ctx.fill(); } }
  ctx.fillStyle = 'rgba(255,120,120,.28)'; for (const s of [-1, 1]) { ctx.beginPath(); ctx.ellipse(s * 56, ey + 30, 16, 9, 0, 0, TAU); ctx.fill(); }
  ctx.strokeStyle = '#26283a'; ctx.lineWidth = 6; ctx.lineCap = 'round'; ctx.fillStyle = '#4a2b33';
  const my = ey + 46;
  if (m > .05 || mood === 'shocked') { ctx.beginPath(); ctx.ellipse(0, my, mood === 'shocked' ? 12 : 17, 5 + (mood === 'shocked' ? 12 : m * 13), 0, 0, TAU); ctx.fill(); }
  else if (mood === 'sad') { ctx.beginPath(); ctx.arc(0, my + 14, 16, Math.PI * 1.2, Math.PI * 1.8); ctx.stroke(); }
  else if (mood === 'thinking') { ctx.beginPath(); ctx.moveTo(-12, my); ctx.lineTo(14, my - 3); ctx.stroke(); }
  else { ctx.beginPath(); ctx.arc(0, my - 8, 18, .2 * Math.PI, .8 * Math.PI); ctx.stroke(); }
  ctx.restore();
}

defineStyle({
  name: 'Soft 3D', font: FONT, accent: TH.accent, palette: TH.ic, push: .05,
  iconLook: { mode: 'flat', line: '#2a2f4a', lw: 0 },
  transition: 'soft', transitionTime: .45, groundY: 1290,
  headline: { fill: TH.accent, size: 58, y: 300, weight: 700, spacing: 6 },
  caption: { fill: TH.ink, hl: TH.accent, weight: 700, y: 1540, size: 88, box: TH.dark ? '#2b3150' : '#ffffff', boxShadow: SHADOW, radius: 34 },
  ui: { handle: TH.dark ? 'rgba(242,244,251,.55)' : 'rgba(31,42,68,.45)', bar: TH.accent },
  bg(t, s, L, i) {
    // seamless studio: wall curving into the floor, a soft key light behind the subject
    const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, TH.wall[0]); g.addColorStop(.6, TH.wall[1]); g.addColorStop(.72, TH.floor); g.addColorStop(1, tint(TH.floor, TH.dark ? .9 : .96));
    ctx.fillStyle = g; ctx.fillRect(-100, -100, W + 200, H + 200);
    glow(540, 820, 620, TH.dark ? '#5562a8' : '#ffffff', TH.dark ? .35 : .7);
    // a few blurred floating shapes for depth
    const r = rng(i * 17 + 3);
    ctx.save(); ctx.filter = 'blur(16px)';
    for (let k = 0; k < 3; k++) { const x = k % 2 ? 900 + r() * 120 : 40 + r() * 120, y = 520 + r() * 700, rad = 40 + r() * 50; sphere(x + Math.sin(t * .5 + k) * 20, y + Math.cos(t * .4 + k) * 25, rad, TH.ic[k % 4], .22); }
    ctx.restore();
  },
  char(x, y, sc, o) { host(x, y, sc * .95, o); },
  icon(name, x, y, size, t, o = {}) { if (size < 4) return; obj3d(name, x, y, size, o); },
  stage(x, y, p, t) { pedestal(x, y + 235, 240, p); },
  tag(text, x, y, p, o = {}) {
    if (p <= 0) return; const cx = o.align === 'left' ? x + 220 : x, e = easeOut(p);
    ctx.save(); ctx.font = `700 42px ${FONT}`; const w = ctx.measureText(text).width + 64;
    ctx.globalAlpha = e; ctx.translate(0, (1 - e) * 24); softCard(cx - w / 2, y - 36, w, 72, 36);
    ctx.fillStyle = TH.ink; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, cx, y + 2); ctx.restore();
  },
  bubble(x, y, r, icon, p, t) {
    if (p <= 0) return; const e = back(p); ctx.save(); ctx.translate(x, y); ctx.scale(e, e);
    softCard(-r, -r, r * 2, r * 2, r); obj3d(icon, 0, -6, r * 1.1, { floorY: r * .62 }); ctx.restore();
  },
  number(text, x, y, p, t) {
    ctx.save(); const e = easeOut(p); ctx.globalAlpha = clamp(p * 2); ctx.translate(x, y + (1 - e) * 40);
    const size = fitFont(text, FONT, 800, 220, W - 160); ctx.font = `800 ${size}px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.shadowColor = SHADOW; ctx.shadowBlur = 30; ctx.shadowOffsetY = 14; ctx.fillStyle = TH.ink; ctx.fillText(text, 0, 0);
    ctx.shadowColor = 'transparent'; ctx.fillStyle = TH.accent; ctx.beginPath(); ctx.roundRect(-120 * e, size * .62, 240 * e, 14, 7); ctx.fill(); ctx.restore();
  },
  vs(x, y, p, t) {
    if (p <= 0) return; const e = back(p); ctx.save(); ctx.translate(x, y); ctx.scale(e, e); softCard(-48, -48, 96, 96, 48);
    ctx.fillStyle = TH.accent; ctx.font = `700 40px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('vs', 0, 2); ctx.restore();
  },
});
