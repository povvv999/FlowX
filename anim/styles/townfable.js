// Town Fable: a picture-book town told like a bedtime story. Rolling hills, little houses, a soft sun,
// painted shapes outlined in a darker tint (never black), serif text on a cream page.
const TF = { ink: '#4a3324', cream: '#fff6e3', red: '#d9614c', sun: '#ffcf5a' };
function hill(y, amp, col, ph) { ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(0, H); for (let x = 0; x <= W; x += 20) ctx.lineTo(x, y + Math.sin(x / 260 + ph) * amp); ctx.lineTo(W, H); ctx.closePath(); ctx.fill(); }
function cottage(x, y, s, wall, roof, k) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  ctx.fillStyle = wall; ctx.strokeStyle = tint(wall, .6); ctx.lineWidth = 4;
  ctx.beginPath(); ctx.roundRect(-50, -70, 100, 70, 6); ctx.fill(); ctx.stroke();
  ctx.fillStyle = roof; ctx.strokeStyle = tint(roof, .6); ctx.beginPath(); ctx.moveTo(-62, -66); ctx.lineTo(0, -122); ctx.lineTo(62, -66); ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.fillStyle = k ? '#ffe39a' : '#9cc7d9'; ctx.fillRect(-32, -52, 22, 20); ctx.fillStyle = tint(roof, .7); ctx.beginPath(); ctx.roundRect(8, -40, 22, 40, [11, 11, 0, 0]); ctx.fill();
  ctx.restore();
}
defineStyle({
  name: 'Town Fable', font: 'Georgia, "Iowan Old Style", "Times New Roman", serif', accent: TF.red,
  palette: ['#d9614c', '#f2b84b', '#6fa8c7', '#7cb36b', '#fff6e3'],
  iconLook: { mode: 'flat', line: '#6b4a33', lw: 5 },
  charLook: { shape: 'blob', body: '#7cb36b', skin: '#f6cfa8', line: '#6b4a33', lw: 6, hair: '#8a4f2a' },
  transition: 'page', transitionTime: .5, host: true, hostX: 870,
  tagLook: { bg: TF.cream, fg: TF.ink, line: '#b58c62', lw: 4, size: 44, weight: 700, font: 'Georgia, serif', radius: 14 },
  numberLook: { fill: TF.red, stroke: TF.cream, strokeW: 14, size: 220, font: 'Georgia, serif' },
  headline: { fill: TF.ink, size: 84, y: 300, weight: 700, upper: false, box: 'rgba(255,246,227,.88)', radius: 18 },
  caption: { fill: TF.ink, hl: TF.red, weight: 700, upper: false, y: 1560, size: 92, box: 'rgba(255,246,227,.92)', radius: 30 },
  ui: { handle: 'rgba(74,51,36,.75)', bar: TF.red },
  groundY: 1300,
  bg(t, s, L, i) {
    const night = (s.anim || {}).place === 'night' || (s.anim || {}).place === 'space';
    sky(night ? '#253a6b' : '#9fd3ef', night ? '#6b6aa8' : '#fdeccb');
    const sx = 220 + i * 40, sy = 520 - Math.sin(L * .3) * 20;
    glow(sx, sy, 260, night ? '#fff6c9' : TF.sun, .45);
    ctx.fillStyle = night ? '#fff6c9' : TF.sun; ctx.beginPath(); ctx.arc(sx, sy, 80, 0, TAU); ctx.fill();
    for (let k = 0; k < 3; k++) { const x = ((k * 400 + t * 25 + i * 90) % (W + 400)) - 200, y = 650 + k * 90;
      ctx.fillStyle = 'rgba(255,255,255,.85)'; ctx.beginPath(); ctx.arc(x, y, 50, 0, TAU); ctx.arc(x + 55, y - 25, 60, 0, TAU); ctx.arc(x + 115, y, 48, 0, TAU); ctx.fill(); }
    hill(1050, 40, night ? '#3c5e55' : '#a9d18e', i);
    const r = rng(i + 3);
    for (let k = 0; k < 6; k++) cottage(80 + k * 190 + r() * 40, 1080 + r() * 30, .9 + r() * .3, ['#f3e2c3', '#f6d3c0', '#e8e2d0'][k % 3], ['#d9614c', '#6fa8c7', '#c98a4b'][k % 3], night);
    hill(1210, 30, night ? '#2f4a43' : '#86bf6c', i + 2);
    for (let k = 0; k < 18; k++) { const x = r() * W, y = 1320 + r() * 500; ctx.fillStyle = ['#ffffff', '#ffd23f', '#ff9db0'][k % 3]; ctx.beginPath(); ctx.arc(x, y + Math.sin(t * 2 + k) * 3, 9, 0, TAU); ctx.fill(); }
    ctx.fillStyle = 'rgba(120,80,40,.07)'; for (let k = 0; k < 40; k += 2) ctx.fillRect(0, 0, k, H);
  },
  icon(name, x, y, size, t, o = {}) { if (size < 2) return; ctx.save(); ctx.fillStyle = 'rgba(90,60,40,.15)'; ctx.beginPath(); ctx.ellipse(x, y + size * .52, size * .35, size * .06, 0, 0, TAU); ctx.fill(); ctx.restore(); drawIcon(name, x, y, size, o); },
  bubble(x, y, r, icon, p, t) { bubble(x, y, r, icon, p, { bg: TF.cream, line: '#b58c62', lw: 6, thought: true }); },
  stage(x, y, p, t) { if (p <= 0) return; ctx.save(); ctx.globalAlpha = p; ctx.fillStyle = TF.cream; ctx.strokeStyle = '#b58c62'; ctx.lineWidth = 6; ctx.beginPath(); ctx.ellipse(x, y, 320 * easeOut(p), 300 * easeOut(p), 0, 0, TAU); ctx.fill(); ctx.stroke(); ctx.restore(); },
});
