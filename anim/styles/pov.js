// POV: You Decide. Second-person, game-show energy: the viewer is "you", choices come up as two cards
// with a countdown ring, a finger taps one, a vote bar fills. Iris cuts between beats.
const POVC = { a: '#ff4d8d', b: '#4d7cff', ink: '#14121f', gold: '#ffd23f' };
function card(x, y, w, h, col, icon, text, p, sel, t) {
  if (p <= 0) return; const k = back(p);
  ctx.save(); ctx.translate(x, y); ctx.scale(k * (sel ? 1.06 : 1), k * (sel ? 1.06 : 1)); ctx.rotate(sel ? Math.sin(t * 8) * .02 : 0);
  ctx.fillStyle = 'rgba(0,0,0,.35)'; rrect(-w / 2 + 10, -h / 2 + 14, w, h, 40); ctx.fill();
  ctx.fillStyle = col; rrect(-w / 2, -h / 2, w, h, 40); ctx.fill();
  if (sel) { ctx.strokeStyle = POVC.gold; ctx.lineWidth = 12; rrect(-w / 2, -h / 2, w, h, 40); ctx.stroke(); }
  ctx.fillStyle = 'rgba(255,255,255,.18)'; ctx.beginPath(); ctx.arc(0, -h * .12, w * .36, 0, TAU); ctx.fill();
  drawIcon(icon, 0, -h * .12, w * .5);
  if (text) { ctx.fillStyle = '#fff'; const sz = fitFont(text.toUpperCase(), STYLE.font, 900, 52, w - 50); ctx.font = `900 ${sz}px ${STYLE.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text.toUpperCase(), 0, h * .32); }
  ctx.restore();
}
function finger(x, y, p) { if (p <= 0) return; ctx.save(); ctx.translate(x, y + (1 - easeOut(p)) * 300); ctx.rotate(-.35);
  ctx.fillStyle = '#f2c39b'; ctx.strokeStyle = POVC.ink; ctx.lineWidth = 7; rrect(-34, -20, 68, 190, 34); ctx.fill(); ctx.stroke();
  rrect(-60, 110, 120, 140, 50); ctx.fill(); ctx.stroke(); ctx.restore(); }
defineStyle({
  name: 'POV: You Decide', font: '"Arial Rounded MT Bold", "Avenir Next", Arial, sans-serif', accent: POVC.gold,
  palette: ['#ff4d8d', '#ffd23f', '#4d7cff', '#4ddb8f', '#ffffff'],
  iconLook: { mode: 'flat', line: POVC.ink, lw: 5 },
  charLook: { shape: 'blob', body: '#ff4d8d', skin: '#f2c39b', line: POVC.ink, lw: 7, hair: '#2b1a12' },
  transition: 'iris', transitionTime: .42,
  tagLook: { bg: POVC.gold, fg: POVC.ink, size: 46 },
  numberLook: { fill: POVC.gold, stroke: POVC.ink, strokeW: 16, size: 230 },
  headline: { fill: POVC.ink, box: '#fff', size: 80, y: 330, radius: 26 },
  caption: { fill: '#fff', hl: POVC.ink, hlBox: POVC.gold, stroke: POVC.ink, strokeW: 12, y: 1530, size: 98 },
  ui: { handle: 'rgba(255,255,255,.8)', bar: POVC.gold },
  bg(t, s, L, i) {
    const g = ctx.createLinearGradient(0, 0, W, H); g.addColorStop(0, ['#2a1b5e', '#3a1145', '#102a5e'][i % 3]); g.addColorStop(1, '#0d0b1a'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    // rotating spotlight rays
    ctx.save(); ctx.translate(540, 900); ctx.rotate(t * .15);
    for (let k = 0; k < 12; k++) { ctx.rotate(TAU / 12); ctx.fillStyle = k % 2 ? 'rgba(255,255,255,.035)' : 'rgba(255,77,141,.05)'; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-120, -1600); ctx.lineTo(120, -1600); ctx.closePath(); ctx.fill(); }
    ctx.restore();
    if (i === 0) { const p = back(prog(L, 0, .4)); ctx.save(); ctx.translate(540, 175); ctx.scale(p, p); pill('POV:', 0, 0, { size: 60, bg: POVC.a, fg: '#fff' }); ctx.restore(); }
  },
  kinds: {
    choice(s, L, t, st) {
      const a = s.anim || {}, dur = s.end - s.start, pick = a.pick === 2 ? 2 : 1;
      const decide = Math.max(1, dur * .62);
      card(290, 860, 420, 560, POVC.a, a.icon, a.label || 'A', prog(L, 0, .4), L > decide && pick === 1, t);
      card(790, 860, 420, 560, POVC.b, a.icon2 || 'question', a.label2 || 'B', prog(L, .15, .55), L > decide && pick === 2, t);
      // countdown ring
      const cd = prog(L, .4, decide); if (L < decide + .3) { ctx.save(); ctx.lineWidth = 16; ctx.strokeStyle = 'rgba(255,255,255,.2)'; ctx.beginPath(); ctx.arc(540, 1240, 62, 0, TAU); ctx.stroke();
        ctx.strokeStyle = POVC.gold; ctx.beginPath(); ctx.arc(540, 1240, 62, -Math.PI / 2, -Math.PI / 2 + TAU * (1 - cd)); ctx.stroke();
        ctx.fillStyle = '#fff'; ctx.font = `900 60px ${STYLE.font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(String(Math.max(1, Math.ceil(3 * (1 - cd)))), 540, 1244); ctx.restore(); }
      finger(pick === 1 ? 400 : 900, 1110, prog(L, decide - .35, decide));
      // vote bar
      const v = easeOut(prog(L, decide, decide + .8)); if (v > 0) { const share = (pick === 1 ? .68 : .32);
        ctx.fillStyle = POVC.b; rrect(140, 1210, 800, 54, 27); ctx.fill(); ctx.fillStyle = POVC.a; rrect(140, 1210, 800 * share * v + 1, 54, 27); ctx.fill(); }
    },
    character(s, L, t, st) { // you, seen as the viewer would: big face close up, looking at the camera
      const a = s.anim || {}; const e = back(prog(L, 0, .5));
      st.char(540, 1500 + (1 - e) * 500, 1.7, { t, mood: a.mood || 'shocked', talk: talk(t), arm: 'none', seed: 1 });
      if (a.icon) st.bubble(820, 560, 125, a.icon, prog(L, .3, .7), t);
      if (a.label) st.tag(a.label, 540, 1150, prog(L, .5, .9));
    },
  },
  vs(x, y, p, t) { if (p <= 0) return; pill('OR', x, y, { p, size: 56, bg: '#fff', fg: POVC.ink }); },
});
