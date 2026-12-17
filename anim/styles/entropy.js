// Entropy: dark lab of glowing lines. Particles fly in from chaos and lock into each shape,
// a perspective grid hums underneath, cuts glitch.
const NEON = ['#39f3ff', '#ff3df2', '#ffe14d', '#7dff8a', '#ffffff'];
function particles(x, y, r, p, t, col, n = 90, seed = 1) {
  const g = rng(seed);
  for (let k = 0; k < n; k++) {
    const a = k / n * TAU, sx = g() * W, sy = g() * H, tx = x + Math.cos(a) * r, ty = y + Math.sin(a) * r;
    const q = easeOut(clamp(p * 1.3 - g() * .3)), px = lerp(sx, tx, q), py = lerp(sy, ty, q);
    ctx.fillStyle = rgba(col, .35 + .65 * q); ctx.fillRect(px - 3, py - 3, 6, 6);
    if (q > .98) { ctx.fillStyle = rgba(col, .25); ctx.fillRect(px - 2 + Math.sin(t * 3 + k) * 14, py - 2 + Math.cos(t * 2 + k) * 14, 4, 4); }
  }
}
defineStyle({
  name: 'Entropy', font: 'Futura, "Avenir Next Condensed", "Helvetica Neue", sans-serif', accent: '#39f3ff',
  palette: NEON, iconLook: { mode: 'neon', line: '#39f3ff', lw: 5 },
  charLook: { shape: 'bean', body: '#0f1530', skin: '#1d2550', line: '#39f3ff', lw: 6 },
  transition: 'glitch', transitionTime: .3,
  tagLook: { bg: 'rgba(57,243,255,.12)', fg: '#39f3ff', line: '#39f3ff', lw: 3, size: 42, radius: 6, font: 'Menlo, monospace' },
  numberLook: { fill: '#ffffff', glow: '#39f3ff', size: 240, font: 'Menlo, monospace' },
  headline: { fill: '#ffffff', size: 88, y: 300 },
  caption: { fill: '#e8f6ff', hl: '#39f3ff', glow: '#39f3ff', y: 1520, size: 100 },
  ui: { handle: 'rgba(57,243,255,.6)', bar: '#ff3df2' },
  bg(t, s, L, i) {
    sky('#02030a', '#0b0f2a');
    // perspective grid floor
    ctx.save(); ctx.strokeStyle = 'rgba(57,243,255,.25)'; ctx.lineWidth = 2;
    const hz = 1150;
    for (let k = -12; k <= 12; k++) { ctx.beginPath(); ctx.moveTo(540 + k * 18, hz); ctx.lineTo(540 + k * 260, H); ctx.stroke(); }
    for (let k = 0; k < 14; k++) { const z = ((k + t * .8) % 14) / 14, y = hz + Math.pow(z, 2.2) * (H - hz); ctx.globalAlpha = z; ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
    ctx.restore();
    glow(540, hz, 700, '#ff3df2', .18);
    // drifting dust
    const r = rng(9); for (let k = 0; k < 120; k++) { const x = (r() * W + t * 20 * (r() - .5) * 4 + W) % W, y = (r() * H - t * 30 * r() + H) % H; ctx.fillStyle = rgba('#39f3ff', .15 + r() * .3); ctx.fillRect(x, y, 3, 3); }
  },
  icon(name, x, y, size, t, o = {}) { if (size < 2) return; ctx.save(); ctx.globalCompositeOperation = 'lighter'; drawIcon(name, x, y, size, o); ctx.restore(); },
  bubbleLook: { bg: '#0b1030', line: '#39f3ff', lw: 5 },
  stage(x, y, p, t) { particles(x, y, 300, p, t, '#39f3ff', 110, 4); ctx.save(); ctx.strokeStyle = rgba('#39f3ff', .4 * p); ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(x, y, 300, t, t + 4.5); ctx.stroke(); ctx.restore(); },
  vs(x, y, p, t) { if (p <= 0) return; ctx.save(); ctx.globalAlpha = p; ctx.strokeStyle = '#ff3df2'; ctx.shadowColor = '#ff3df2'; ctx.shadowBlur = 20; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(x, y - 260 * p); ctx.lineTo(x, y + 260 * p); ctx.stroke(); ctx.restore(); },
  fx(t, s, L) { ctx.fillStyle = 'rgba(255,255,255,.035)'; for (let y = (t * 120) % 6; y < H; y += 6) ctx.fillRect(0, y, W, 2); },
});
