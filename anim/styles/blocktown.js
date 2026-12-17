// Block world: everything is cubes. An isometric block ground, pixel clouds, a blocky hero,
// icons blown up from tiny pixel art, and cuts that rebuild the screen block by block.
const GRASS = '#5fbf4a', DIRT = '#8b5a33', SKYB = ['#78c6ff', '#c9ecff'];
function cube(x, y, s, top, left, right) {
  ctx.fillStyle = top; ctx.beginPath(); ctx.moveTo(x, y - s / 2); ctx.lineTo(x + s, y); ctx.lineTo(x, y + s / 2); ctx.lineTo(x - s, y); ctx.closePath(); ctx.fill();
  ctx.fillStyle = left; ctx.beginPath(); ctx.moveTo(x - s, y); ctx.lineTo(x, y + s / 2); ctx.lineTo(x, y + s * 1.5); ctx.lineTo(x - s, y + s); ctx.closePath(); ctx.fill();
  ctx.fillStyle = right; ctx.beginPath(); ctx.moveTo(x + s, y); ctx.lineTo(x, y + s / 2); ctx.lineTo(x, y + s * 1.5); ctx.lineTo(x + s, y + s); ctx.closePath(); ctx.fill();
}
const PLACE_BLOCK = { ocean: ['#2f7fd6', '#2566b0', '#1d5190'], desert: ['#f0d58c', '#d4b66a', '#bf9f55'], space: ['#5a5a6e', '#45455a', '#36364a'],
  night: ['#3f8f3a', '#5c3c22', '#4a301b'], body: ['#ff9aa8', '#d97886', '#c4636f'], lab: ['#cfd8e3', '#aab6c4', '#93a0b0'] };
defineStyle({
  name: 'Block world', font: 'Silom, "Arial Black", sans-serif', accent: '#ffd23f',
  palette: ['#e84a3c', '#ffd23f', '#3fa7ff', '#5fbf4a', '#ffffff'],
  iconLook: { mode: 'flat', line: '#2b2b2b', lw: 0 },
  charLook: { shape: 'block', body: '#3fa7ff', skin: '#e9b48a', hair: '#4a2f1b' },
  transition: 'blocks', transitionTime: .5,
  tagLook: { bg: '#3b3b3b', fg: '#fff', size: 44, radius: 0, line: '#9a9a9a', lw: 6, weight: 900 },
  numberLook: { fill: '#ffd23f', stroke: '#3b2a00', strokeW: 18, size: 240 },
  headline: { fill: '#fff', stroke: '#2b2b2b', strokeW: 14, size: 94, y: 300 },
  caption: { fill: '#fff', hl: '#ffd23f', stroke: '#2b2b2b', strokeW: 14, y: 1530, size: 100 },
  ui: { handle: '#fff', handleStroke: '#2b2b2b', bar: '#5fbf4a' },
  groundY: 1240,
  bg(t, s, L, i) {
    const place = (s.anim || {}).place;
    if (place === 'space' || place === 'night') { sky('#0a0f2e', '#2b2f6b'); const r = rng(3); ctx.fillStyle = '#fff'; for (let k = 0; k < 80; k++) ctx.fillRect(Math.floor(r() * 54) * 20, Math.floor(r() * 50) * 20, 8, 8); }
    else if (place === 'ocean') sky('#4fb3ff', '#1e6fbf');
    else sky(SKYB[0], SKYB[1]);
    // pixel sun and clouds
    ctx.fillStyle = '#fff6a8'; ctx.fillRect(800, 200, 120, 120);
    for (let k = 0; k < 3; k++) { const x = ((k * 420 + t * 40) % (W + 400)) - 300, y = 480 + k * 130; ctx.fillStyle = 'rgba(255,255,255,.95)'; ctx.fillRect(x, y, 240, 60); ctx.fillRect(x + 60, y - 40, 120, 40); }
    // isometric ground of cubes
    const [top, l, r2] = PLACE_BLOCK[place] || [GRASS, DIRT, '#6e4627'], s2 = 70;
    for (let row = 0; row < 12; row++) for (let col = -1; col < 9; col++) {
      const x = col * s2 * 2 + (row % 2) * s2, y = 1180 + row * s2 / 2;
      const h = Math.floor(hash2(col, row + i * 7) * 3) === 0 ? -s2 / 2 : 0;
      cube(x, y + h, s2, top, l, r2);
      if (row === 0 && hash2(col, 99 + i) > .7 && place !== 'ocean') { cube(x, y - s2 * 1.1, s2 * .6, '#3d8a33', '#2f6b28', '#25561f'); cube(x, y - s2 * 1.6, s2 * .6, '#3d8a33', '#2f6b28', '#25561f'); }
    }
  },
  icon(name, x, y, size, t, o = {}) {
    if (size < 2) return; const bob = Math.round(Math.sin(t * 3) * 3) * 4;
    ctx.save(); ctx.fillStyle = 'rgba(0,0,0,.2)'; ctx.fillRect(x - size * .35, y + size * .5, size * .7, size * .08); ctx.restore();
    drawIconPixel(name, x, y + bob, size);
  },
  bubble(x, y, r, icon, p, t) { if (p <= 0) return; const k = back(p); ctx.save(); ctx.translate(x, y); ctx.scale(k, k);
    ctx.fillStyle = '#fff'; ctx.fillRect(-r, -r, r * 2, r * 2); ctx.strokeStyle = '#2b2b2b'; ctx.lineWidth = 10; ctx.strokeRect(-r, -r, r * 2, r * 2);
    ctx.fillRect(-r * .7, r, 40, 40); drawIconPixel(icon, 0, 0, r * 1.5); ctx.restore(); },
  stage(x, y, p, t) { if (p <= 0) return; cube(x, y + 260, 160 * easeOut(p), '#c9c9c9', '#9a9a9a', '#7c7c7c'); },
});
