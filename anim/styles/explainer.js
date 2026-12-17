// Explainer: clean flat motion graphics. Soft pastel world, bean-shaped host, rounded pills, slide cuts.
defineStyle({
  name: 'Explainer', font: '"Avenir Next", "Helvetica Neue", Arial, sans-serif', accent: '#ff6b5b',
  palette: ['#ff6b5b', '#ffc93c', '#4ea8de', '#5fd39a', '#ffffff'],
  iconLook: { mode: 'flat', line: '#20243a', lw: 5 },
  charLook: { shape: 'bean', body: '#4ea8de', skin: '#ffd9b8', line: '#20243a', lw: 6 },
  transition: 'slide', host: true, hostX: 880,
  tagLook: { bg: '#20243a', fg: '#fff', size: 44, weight: 800 },
  numberLook: { fill: '#20243a', size: 230 },
  headline: { fill: '#20243a', size: 92, y: 300, weight: 900 },
  caption: { fill: '#20243a', hl: '#ffffff', hlBox: '#ff6b5b', weight: 900, y: 1520, size: 96 },
  ui: { handle: 'rgba(32,36,58,.6)', bar: '#ff6b5b' },
  bg(t, s, L, i) {
    const pal = [['#eaf4ff', '#d6ebff'], ['#fff3e3', '#ffe4c4'], ['#eafaf1', '#d2f3e2'], ['#f3ecff', '#e2d6ff']][i % 4];
    sky(pal[0], pal[1]);
    const r = rng(i * 31 + 5);
    for (let k = 0; k < 7; k++) {
      const x = r() * W, y = r() * H, rad = 80 + r() * 220, d = Math.sin(t * .4 + k) * 30;
      ctx.fillStyle = rgba(['#ffffff', '#ffc93c', '#4ea8de', '#ff6b5b'][k % 4], .18);
      ctx.beginPath(); ctx.arc(x + d, y - d * .6, rad, 0, TAU); ctx.fill();
    }
    // floor line the host stands on
    ctx.fillStyle = rgba('#20243a', .08); ctx.fillRect(0, 1290, W, 630);
    ctx.fillStyle = rgba('#20243a', .15); ctx.fillRect(0, 1290, W, 6);
  },
  stage(x, y, p, t) { ctx.fillStyle = rgba('#ffffff', .9 * p); ctx.beginPath(); ctx.arc(x, y, 300 * easeOut(p), 0, TAU); ctx.fill(); },
});
