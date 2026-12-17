// Block City 3D: a real 3D town (Three.js, rendered on the GPU in Chrome). Rounded-block buildings with
// shops, trees, lamps and parked cars; blocky characters who walk, wave, point and react, with a face
// that blinks and talks; floating cards and numbers; a different street corner and camera for every scene.
// Captions and the headline are drawn on top by kit.js.
const T3 = THREE;
const glc = document.createElement('canvas'); glc.width = SW; glc.height = SH;
const renderer = new T3.WebGLRenderer({ canvas: glc, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(SW, SH, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = T3.PCFSoftShadowMap;
renderer.outputColorSpace = T3.SRGBColorSpace; renderer.toneMapping = T3.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
const scene = new T3.Scene();
const camera = new T3.PerspectiveCamera(WIDE ? 2 * Math.atan(Math.tan(25 * Math.PI / 180) * 1080 / 1920) * 180 / Math.PI : 50, SW / SH, 0.1, 400);
if (DATA.shiftX) camera.setViewOffset(SW, SH, -DATA.shiftX, 0, SW, SH);   // thumbnails: scene to the right, words on the left
const hemi = new T3.HemisphereLight('#dff1ff', '#8a7a6a', 1.1); scene.add(hemi);
const sun = new T3.DirectionalLight('#fff4e0', 2.4); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 22, bottom: -22, near: 1, far: 120 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02; scene.add(sun); scene.add(sun.target);

const RNG = rng(strSeed(DATA.title || 'city'));
const pick = a => a[Math.floor(RNG() * a.length)];
const SPAN = 15;                                   // each scene happens on its own stretch of street

// ---------------------------------------------------------------- helpers
const MATS = {};
const mat = (c, o = {}) => { const k = c + JSON.stringify(o); return MATS[k] || (MATS[k] = new T3.MeshStandardMaterial(Object.assign({ color: c, roughness: .78, metalness: 0 }, o))); };
const GEO = {};
function rbox(w, h, d, r = .1) {
  const k = [w, h, d, r].join(); if (GEO[k]) return GEO[k];
  r = Math.min(r, w / 2 - .001, h / 2 - .001, d / 2 - .001);
  const s = new T3.Shape(), x = -w / 2 + r, y = -h / 2 + r, ww = w - 2 * r, hh = h - 2 * r;
  s.moveTo(x, y); s.lineTo(x + ww, y); s.lineTo(x + ww, y + hh); s.lineTo(x, y + hh); s.closePath();
  const g = new T3.ExtrudeGeometry(s, { depth: d - 2 * r, bevelEnabled: true, bevelThickness: r, bevelSize: r, bevelSegments: 3, curveSegments: 3 });
  g.translate(0, 0, -(d - 2 * r) / 2); g.computeVertexNormals(); return (GEO[k] = g);
}
function block(w, h, d, color, r = .1, o = {}) { const m = new T3.Mesh(rbox(w, h, d, r), mat(color, o)); m.castShadow = m.receiveShadow = true; return m; }
function canvasTex(w, h, fn) { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); const t = new T3.CanvasTexture(c); t.colorSpace = T3.SRGBColorSpace; t.anisotropy = 4; return t; }
function withCtx(c2, fn) { const main = ctx; ctx = c2; try { fn(); } finally { ctx = main; } }   // kit's 2D helpers draw into any canvas

// ---------------------------------------------------------------- the town
const town = new T3.Group(); scene.add(town);
const N = Math.max(1, SC.length), X0 = -12, X1 = N * SPAN + 12;
// road, sidewalk, curb, lane dashes
const road = new T3.Mesh(new T3.BoxGeometry(X1 - X0 + 80, .2, 30), mat('#4b505c')); road.position.set((X0 + X1) / 2, -.1, 14); road.receiveShadow = true; town.add(road);
const walk = new T3.Mesh(new T3.BoxGeometry(X1 - X0 + 80, .3, 9), mat('#d9d4cc')); walk.position.set((X0 + X1) / 2, .05, -5.5); walk.receiveShadow = true; town.add(walk);
const curb = new T3.Mesh(new T3.BoxGeometry(X1 - X0 + 80, .34, .35), mat('#bdb6ab')); curb.position.set((X0 + X1) / 2, .07, -1.05); curb.receiveShadow = true; town.add(curb);
for (let x = X0 - 30; x < X1 + 30; x += 4) { const d = new T3.Mesh(new T3.BoxGeometry(2, .02, .25), mat('#f4f1e8')); d.position.set(x, .01, 5); town.add(d); }
for (let x = X0 - 30; x < X1 + 30; x += 1.5) { const tl = new T3.Mesh(new T3.BoxGeometry(.04, .02, 8.6), mat('#cbc4b9')); tl.position.set(x, .21, -5.5); town.add(tl); }

const WALLS = ['#f6c9a8', '#a8d8f0', '#f3e1a0', '#c9b8f2', '#a9e3c4', '#f5b5c4', '#f0d2b0', '#b9d4f7'];
const AWN = [['#ff6b5b', '#ffffff'], ['#3b82f6', '#ffffff'], ['#22b07d', '#ffffff'], ['#ffb547', '#ffffff'], ['#8b5cf6', '#ffffff']];
const SIGNS = ['CAFE', 'BOOKS', 'PIZZA', 'GYM', 'ARCADE', 'BAKERY', 'MARKET', 'SHOES', 'RAMEN', 'TOYS', 'DONUTS', 'FLOWERS', 'MUSIC', 'TACOS'];
const winGeo = new T3.BoxGeometry(.85, 1.05, .12), winMat = mat('#9fd3ff', { roughness: .25, metalness: .1, emissive: '#ffd27a', emissiveIntensity: 0 });
const winSpots = [];
const lampHeads = [];
for (let x = X0 - 20; x < X1 + 20;) {
  const w = 6 + Math.floor(RNG() * 3) * 1.5, h = 5.5 + Math.floor(RNG() * 6) * 1.6, wall = pick(WALLS), z = -13;
  const b = block(w - .3, h, 8, wall, .25); b.position.set(x + w / 2, h / 2, z); town.add(b);
  const roof = block(w - .1, .4, 8.2, tint(wall, .8), .15); roof.position.set(x + w / 2, h + .2, z); town.add(roof);
  for (let fy = 3.6; fy < h - .8; fy += 1.8) for (let fx = x + 1.1; fx < x + w - .9; fx += 1.4) winSpots.push([fx + .2, fy, z + 4.02]);
  // shop front: door, glass, striped awning, sign
  const door = block(1, 2, .2, tint(wall, .55), .05); door.position.set(x + 1.4, 1.15, z + 4.05); town.add(door);
  const glass = new T3.Mesh(new T3.BoxGeometry(w - 3.2, 1.5, .12), mat('#bfe3ff', { roughness: .15, metalness: .2 })); glass.position.set(x + w / 2 + .6, 1.3, z + 4.05); town.add(glass);
  const [a1, a2] = pick(AWN), awnTex = canvasTex(256, 64, (g, cw, ch) => { for (let k = 0; k < 8; k++) { g.fillStyle = k % 2 ? a2 : a1; g.fillRect(k * cw / 8, 0, cw / 8, ch); } });
  const awn = new T3.Mesh(new T3.BoxGeometry(w - .8, .08, 1.4), new T3.MeshStandardMaterial({ map: awnTex, roughness: .8 })); awn.position.set(x + w / 2, 2.55, z + 4.6); awn.rotation.x = .32; awn.castShadow = true; town.add(awn);
  const word = pick(SIGNS), signTex = canvasTex(512, 128, (g, cw, ch) => { g.fillStyle = '#ffffff'; g.beginPath(); g.roundRect(4, 4, cw - 8, ch - 8, 40); g.fill(); g.fillStyle = '#2a2f45'; g.font = '900 72px "Avenir Next", Arial'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(word, cw / 2, ch / 2 + 4); });
  const sign = new T3.Mesh(new T3.PlaneGeometry(2.6, .65), new T3.MeshStandardMaterial({ map: signTex, roughness: .6, emissive: '#ffffff', emissiveMap: signTex, emissiveIntensity: .15 })); sign.position.set(x + w / 2, 3.25, z + 4.08); town.add(sign);
  x += w;
}
const windows = new T3.InstancedMesh(winGeo, winMat, winSpots.length); const _m = new T3.Matrix4();
winSpots.forEach((p, k) => { _m.makeTranslation(...p); windows.setMatrixAt(k, _m); }); windows.castShadow = false; windows.receiveShadow = true; town.add(windows);
const FRONT = [];
// trees, lamps, benches, parked cars along the street
for (let x = X0 - 20, k = 0; x < X1 + 20; x += 5 + RNG() * 3, k++) {
  if (k % 2 === 0) {
    const trunk = block(.35, 1.6, .35, '#8a5a3b', .08); trunk.position.set(x, .95, -7.6); town.add(trunk);
    const crown = block(1.9, 1.7, 1.9, pick(['#5cc46a', '#4fb35e', '#6fd17a']), .45); crown.position.set(x, 2.5, -7.6); town.add(crown);
  } else {
    const pole = block(.14, 3.6, .14, '#3a3f4f', .05); pole.position.set(x, 1.95, -1.6); FRONT.push(pole); town.add(pole);
    const head = block(.55, .3, .55, '#3a3f4f', .1); head.position.set(x, 3.8, -1.6); FRONT.push(head); town.add(head);
    const bulb = new T3.Mesh(new T3.BoxGeometry(.4, .08, .4), mat('#fff6d8', { emissive: '#ffd27a', emissiveIntensity: .2 })); bulb.position.set(x, 3.62, -1.6); town.add(bulb); FRONT.push(bulb); lampHeads.push(bulb);
  }
  if (RNG() < .35) {
    const cx = x + 2, col = pick(['#ff6b5b', '#3b82f6', '#ffd23f', '#22b07d', '#f5f5f5']), car = new T3.Group();
    const body = block(3.2, .8, 1.6, col, .3); body.position.y = .75; car.add(body);
    const cab = block(1.8, .7, 1.45, '#cfe8ff', .25, { roughness: .2 }); cab.position.set(-.2, 1.45, 0); car.add(cab);
    for (const [wx, wz] of [[-1, .78], [1, .78], [-1, -.78], [1, -.78]]) { const wh = new T3.Mesh(new T3.CylinderGeometry(.34, .34, .25, 16), mat('#22252e')); wh.rotation.x = Math.PI / 2; wh.position.set(wx, .36, wz); wh.castShadow = true; car.add(wh); }
    car.position.set(cx, 0, .4); town.add(car); FRONT.push(car);
  }
}
// distant blocks behind the street for depth
for (let x = X0 - 40; x < X1 + 40; x += 7) { const h = 10 + RNG() * 16, b = block(6, h, 6, tint(pick(WALLS), .92), .3); b.position.set(x, h / 2, -26 - RNG() * 8); b.castShadow = false; town.add(b); }

// ---------------------------------------------------------------- people
const SKIN = ['#f2c7a5', '#e0ac85', '#c68863', '#8d5a3c', '#f6d7bf'];
const SHIRT = ['#ff6b5b', '#3b82f6', '#22b07d', '#ffb547', '#8b5cf6', '#ff7ab6', '#14b8a6', '#2a2f45'];
const HAIR = ['#2b1d14', '#5a3a22', '#e3b35b', '#1c1c24', '#a0522d', '#d65a3a'];
function person(seed) {
  const r = rng(seed), p = (a) => a[Math.floor(r() * a.length)];
  const skin = p(SKIN), shirt = p(SHIRT), pants = p(['#2f3a56', '#3b3f4a', '#6b4f3a', '#1f2937', '#4b5563']), hair = p(HAIR);
  const g = new T3.Group(), part = (mesh, y) => { const piv = new T3.Group(); piv.position.y = y; mesh.position.y = -mesh.geometry.parameters?.height / 2 || 0; piv.add(mesh); return piv; };
  const legL = new T3.Group(), legR = new T3.Group();
  for (const [lg, x] of [[legL, -.24], [legR, .24]]) { const m = block(.42, 1.05, .46, pants, .12); m.position.y = -.52; lg.add(m); const shoe = block(.46, .22, .6, '#f4f4f4', .08); shoe.position.set(0, -1.0, .06); lg.add(shoe); lg.position.set(x, 1.1, 0); g.add(lg); }
  const torso = block(1.05, 1.2, .6, shirt, .16); torso.position.y = 1.7; g.add(torso);
  const armL = new T3.Group(), armR = new T3.Group();
  for (const [am, x] of [[armL, -.7], [armR, .7]]) { const m = block(.34, .95, .38, shirt, .12); m.position.y = -.42; am.add(m); const hand = block(.34, .3, .36, skin, .12); hand.position.y = -1.0; am.add(hand); am.position.set(x, 2.2, 0); g.add(am); }
  const head = new T3.Group(); head.position.y = 2.32; g.add(head);
  const skull = block(.98, .95, .9, skin, .2); skull.position.y = .5; head.add(skull);
  const hairTop = block(1.04, .3, .96, hair, .12); hairTop.position.y = .95; head.add(hairTop);
  const hairBack = block(1.04, .55, .3, hair, .1); hairBack.position.set(0, .72, -.36); head.add(hairBack);
  const fc = document.createElement('canvas'); fc.width = fc.height = 256;
  const ft = new T3.CanvasTexture(fc); ft.colorSpace = T3.SRGBColorSpace;
  const face = new T3.Mesh(new T3.PlaneGeometry(.86, .86), new T3.MeshStandardMaterial({ map: ft, transparent: true, roughness: .9 })); face.position.set(0, .45, .456); head.add(face);
  return { g, legL, legR, armL, armR, head, torso, fc, ft, faceKey: '', seed };
}
function drawFace(P, mood, blink, mouth) {
  const key = `${mood}|${blink > .5 ? 1 : 0}|${Math.round(mouth * 4)}`; if (key === P.faceKey) return; P.faceKey = key;
  const g = P.fc.getContext('2d'); g.clearRect(0, 0, 256, 256);
  const ey = 104, big = mood === 'shocked' || mood === 'scared' ? 1.3 : 1;
  g.fillStyle = '#1d1f2b';
  for (const s of [-1, 1]) { g.beginPath(); if (blink > .5) g.ellipse(128 + s * 50, ey, 14 * big, 22 * big, 0, 0, TAU); else g.rect(128 + s * 50 - 16, ey - 3, 32, 7); g.fill(); }
  if (blink > .5) { g.fillStyle = '#fff'; for (const s of [-1, 1]) { g.beginPath(); g.arc(128 + s * 50 + 5, ey - 8, 5, 0, TAU); g.fill(); } }
  g.strokeStyle = '#1d1f2b'; g.lineWidth = 9; g.lineCap = 'round';
  const tilt = { angry: 12, sad: -10, thinking: 6, scared: -8 }[mood] || 0;
  for (const s of [-1, 1]) { g.beginPath(); g.moveTo(128 + s * 30, ey - 44 - (big > 1 ? 10 : 0) + s * tilt * (mood === 'thinking' ? 1 : -1) * 0 + (s > 0 ? tilt : -tilt) * 0); g.lineTo(128 + s * 72, ey - 44 - (big > 1 ? 10 : 0) + tilt * (s > 0 ? -1 : 1) * -1); g.stroke(); }
  g.fillStyle = 'rgba(255,110,110,.35)'; for (const s of [-1, 1]) { g.beginPath(); g.ellipse(128 + s * 74, 150, 18, 10, 0, 0, TAU); g.fill(); }
  const my = 172; g.fillStyle = '#5b2430';
  if (mouth > .08 || mood === 'shocked' || mood === 'scared') { g.beginPath(); g.ellipse(128, my, mood === 'shocked' ? 16 : 24, 6 + Math.max(mouth, mood === 'shocked' ? .9 : 0) * 18, 0, 0, TAU); g.fill(); }
  else if (mood === 'sad') { g.beginPath(); g.arc(128, my + 22, 26, Math.PI * 1.2, Math.PI * 1.8); g.stroke(); }
  else if (mood === 'thinking' || mood === 'angry') { g.beginPath(); g.moveTo(108, my); g.lineTo(150, my - 4); g.stroke(); }
  else { g.beginPath(); g.arc(128, my - 14, 28, .2 * Math.PI, .8 * Math.PI); g.stroke(); }
  P.ft.needsUpdate = true;
}
function pose(P, o) {
  const t = o.t, walk = o.walk || 0, ph = t * 7.5 + P.seed;
  P.g.visible = true; P.g.position.set(o.x, 0, o.z ?? -4); P.g.rotation.y = o.ry || 0;
  const sw = Math.sin(ph) * .65 * walk;
  P.legL.rotation.x = sw; P.legR.rotation.x = -sw;
  P.g.position.y = walk ? Math.abs(Math.sin(ph)) * .08 : Math.sin(t * 2.2 + P.seed) * .015;
  let aL = -sw * .9 + Math.sin(t * 1.6 + P.seed) * .04, aR = sw * .9 - Math.sin(t * 1.6 + P.seed) * .04, zL = .06, zR = -.06, xR = aR;
  if (o.arm === 'wave') { zR = -2.6 + Math.sin(t * 9) * .35; xR = 0; }
  if (o.arm === 'point') { xR = -1.45; zR = -.15; }
  if (o.arm === 'cheer') { zL = 2.7 + Math.sin(t * 8) * .15; zR = -2.7 - Math.sin(t * 8) * .15; aL = 0; xR = 0; }
  if (o.arm === 'shrug') { zL = .9; zR = -.9; aL = -.5; xR = -.5; }
  P.armL.rotation.set(aL, 0, zL); P.armR.rotation.set(xR, 0, zR);
  P.head.rotation.set(o.lookUp || 0, o.headY || Math.sin(t * .9 + P.seed) * .08, 0);
  const blink = ((t + P.seed * .37) % 3.3) < .12 ? 0 : 1;
  drawFace(P, o.mood || 'happy', blink, o.talk || 0);
}
const hero = person(strSeed(DATA.handle || 'hero') + 7), pal1 = person(101), pal2 = person(202), crowd = [303, 404, 505, 606].map(person);
const PEOPLE = [hero, pal1, pal2, ...crowd]; PEOPLE.forEach(P => { P.g.traverse(o => { if (o.isMesh) o.castShadow = true; }); scene.add(P.g); });

// ---------------------------------------------------------------- floating cards
const SPR = {};
function sprite(key, cw, ch, drawFn) {
  let s = SPR[key];
  if (!s) {
    const c = document.createElement('canvas'); c.width = cw; c.height = ch;
    const tex = new T3.CanvasTexture(c); tex.colorSpace = T3.SRGBColorSpace;
    s = SPR[key] = new T3.Sprite(new T3.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false }));
    s.userData = { c, tex, drawn: null, aspect: cw / ch }; scene.add(s);
  }
  return s;
}
function card(key, icon, x, y, z, size, p) {
  const s = sprite('card:' + key, 384, 384);
  if (s.userData.drawn !== icon) {
    const g = s.userData.c.getContext('2d'); g.clearRect(0, 0, 384, 384);
    g.save(); g.shadowColor = 'rgba(30,40,80,.35)'; g.shadowBlur = 26; g.shadowOffsetY = 10; g.fillStyle = '#ffffff'; g.beginPath(); g.roundRect(32, 24, 320, 320, 70); g.fill(); g.restore();
    withCtx(g, () => drawIcon(icon, 192, 184, 210)); s.userData.drawn = icon; s.userData.tex.needsUpdate = true;
  }
  const k = back(p) * size; s.visible = p > 0; s.position.set(x, y + Math.sin(DATA_T * 2.2 + x) * .08, z); s.scale.set(k, k, 1);
}
function label(key, text, x, y, z, height, p, o = {}) {
  if (!o.big) height *= 1.45;
  const s = sprite('label:' + key, 1024, 192);
  const id = text + JSON.stringify(o);
  if (s.userData.drawn !== id) {
    const g = s.userData.c.getContext('2d'); g.clearRect(0, 0, 1024, 192);
    g.font = `800 ${o.big ? 150 : 84}px "Avenir Next", "Helvetica Neue", Arial`; g.textAlign = 'center'; g.textBaseline = 'middle';
    const w = Math.min(1000, g.measureText(text).width + 90);
    if (!o.big) { g.save(); g.shadowColor = 'rgba(30,40,80,.3)'; g.shadowBlur = 20; g.shadowOffsetY = 8; g.fillStyle = o.bg || '#ffffff'; g.beginPath(); g.roundRect(512 - w / 2, 30, w, 132, 66); g.fill(); g.restore(); g.fillStyle = o.fg || '#23263a'; g.fillText(text, 512, 100, 940); }
    else { g.lineWidth = 18; g.lineJoin = 'round'; g.strokeStyle = '#1d2033'; g.strokeText(text, 512, 100, 980); g.fillStyle = o.fg || '#ffe14d'; g.fillText(text, 512, 100, 980); }
    s.userData.drawn = id; s.userData.tex.needsUpdate = true;
  }
  const k = (o.big ? back(p) : easeOut(p)) * height; s.visible = p > 0; s.position.set(x, y, z); s.scale.set(k * s.userData.aspect, k, 1);
}

// ---------------------------------------------------------------- lighting by place
const SKIES = {
  day: { top: '#7cc8ff', bot: '#e6f5ff', sun: 2.4, hemi: 1.1, win: 0, lamp: .2, fog: '#d8eefc', exp: 1.05 },
  sunset: { top: '#ff8f70', bot: '#ffe0b5', sun: 1.8, hemi: .9, win: .5, lamp: .6, fog: '#ffd6b8', exp: 1.0 },
  night: { top: '#0b1438', bot: '#36307a', sun: .35, hemi: .35, win: 1.6, lamp: 3, fog: '#2a2a5e', exp: 1.15 },
};
const skyTex = {}; const skyFor = k => skyTex[k] || (skyTex[k] = canvasTex(4, 256, (g, cw, ch) => { const gr = g.createLinearGradient(0, 0, 0, ch); gr.addColorStop(0, SKIES[k].top); gr.addColorStop(1, SKIES[k].bot); g.fillStyle = gr; g.fillRect(0, 0, cw, ch); }));
scene.fog = new T3.Fog('#d8eefc', 45, 140);
function setSky(place) {
  const k = /night|space/.test(place || '') ? 'night' : /desert|home/.test(place || '') ? 'sunset' : 'day', S = SKIES[k];
  scene.background = skyFor(k); scene.fog.color.set(S.fog); sun.intensity = S.sun; hemi.intensity = S.hemi;
  winMat.emissiveIntensity = S.win; lampHeads.forEach(l => { l.material.emissiveIntensity = S.lamp; }); renderer.toneMappingExposure = S.exp;
}

// ---------------------------------------------------------------- shots
let DATA_T = 0;
const cam = (px, py, pz, tx, ty, tz) => { camera.position.set(px, py, pz); camera.lookAt(tx, ty, tz); };
function shot(s, L, t, i) {
  const a = s.anim || {}, bx = 6 + i * SPAN, dur = Math.max(1, s.end - s.start), p = clamp(L / (dur + .3)), mood = a.mood || 'happy';
  const kind = a.kind || 'object', speaking = talk(t);
  sun.position.set(bx + 14, 26, 18); sun.target.position.set(bx, 0, -4);
  if (kind === 'character') {
    pose(hero, { t, x: bx, z: -4, mood, talk: speaking, arm: a.icon ? 'point' : (mood === 'happy' ? 'wave' : mood === 'shocked' ? 'shrug' : 'none'), ry: a.icon ? .35 : 0, headY: a.icon ? .25 : 0 });
    pose(pal1, { t, x: bx - 4.5, z: -6.5, mood: 'happy', walk: 1, ry: Math.PI / 2 }); pal1.g.position.x = bx - 6 + p * 3;
    if (a.icon) card('c' + i, a.icon, bx + 2.0, 3.8, -3.6, 1.5, prog(L, .3, .8));
    if (a.label) label('l' + i, a.label, bx, .9, -2.6, .55, prog(L, .5, 1));
    cam(bx + 1.1 - p * .5, 2.9, 6.6 - p * 1.2, bx + .7, 2.6, -4);
  } else if (kind === 'number') {
    const pp = prog(L, .1, Math.min(1.6, dur - .2));
    label('n' + i, countText(a.number || a.label || '?', pp), bx, 5.6, -5, 1.6, prog(L, .05, .45), { big: true });
    if (a.label && a.number) label('l' + i, a.label, bx, 4.3, -5, .6, prog(L, .5, .9));
    [[hero, 0, -3.2], [pal1, -1.8, -3.8], [pal2, 1.9, -3.6], [crowd[0], -3.4, -5.2], [crowd[1], 3.3, -5]].forEach(([P, dx, z], k) =>
      pose(P, { t, x: bx + dx, z, mood: k ? 'shocked' : mood, lookUp: -.35, arm: k === 0 ? 'cheer' : k % 2 ? 'shrug' : 'none', ry: dx > 0 ? -.25 : dx < 0 ? .25 : 0 }));
    cam(bx, 1.3 + p * .3, 9.5 - p * 1.2, bx, 3.6, -4.5);
  } else if (kind === 'compare' || kind === 'choice') {
    const t2 = beat(s, 1, 2) - s.start, decide = Math.max(1, dur * .62), chose = kind === 'choice' && L > decide ? (a.pick === 2 ? 2 : 1) : 0;
    pose(pal1, { t, x: bx - 2.1, z: -4, mood: chose === 2 ? 'sad' : 'happy', arm: chose === 1 ? 'cheer' : 'none', ry: .2 });
    pose(pal2, { t, x: bx + 2.1, z: -4, mood: chose === 1 ? 'sad' : 'happy', arm: chose === 2 ? 'cheer' : 'none', ry: -.2 });
    if (kind === 'choice') pose(hero, { t, x: bx, z: -1.6, mood: chose ? 'happy' : 'thinking', talk: speaking, ry: Math.PI, headY: chose ? (chose === 1 ? .5 : -.5) : Math.sin(t * 2) * .4 });
    card('a' + i, a.icon, bx - 2.1, 4.6, -4, chose === 1 ? 1.9 : 1.55, prog(L, 0, .45));
    card('b' + i, a.icon2 || 'question', bx + 2.1, 4.6, -4, chose === 2 ? 1.9 : 1.55, prog(L, kind === 'choice' ? .15 : t2, (kind === 'choice' ? .15 : t2) + .45));
    if (a.label) label('la' + i, a.label, bx - 2.1, 3.55, -3.9, .5, prog(L, .2, .6));
    if (a.label2) label('lb' + i, a.label2, bx + 2.1, 3.55, -3.9, .5, prog(L, kind === 'choice' ? .3 : t2 + .2, (kind === 'choice' ? .3 : t2 + .2) + .4));
    if (chose) card('ok' + i, 'check', bx + (chose === 1 ? -1.2 : 3.0), 5.4, -3.8, .8, prog(L, decide, decide + .35));
    label('vs' + i, kind === 'choice' ? 'or' : 'vs', bx, 4.6, -4, .55, prog(L, .3, .6), { bg: '#23263a', fg: '#ffffff' });
    cam(bx, 3.0, 9.8 - p * .8, bx, 3.0, -4);
  } else if (kind === 'list') {
    const items = (a.items || []).slice(0, 3);
    items.forEach((it, k) => { const at = beat(s, k, items.length) - s.start, x = bx + (k - (items.length - 1) / 2) * 2.05;
      card('i' + i + k, it.icon, x, 5.15, -4.5, 1.45, prog(L, at, at + .4)); label('il' + i + k, it.label || '', x, 4.1, -4.4, .45, prog(L, at + .1, at + .5)); });
    pose(hero, { t, x: bx - 2.2 + p * 4.4, z: -2.4, mood, walk: 1, ry: Math.PI / 2, headY: -.6 });
    cam(bx, 3.1, 9.6, bx, 3.9, -4.5);
  } else if (kind === 'place') {
    const hx = bx - 4 + p * 7;
    pose(hero, { t, x: hx, z: -3.4, mood, walk: 1, ry: Math.PI / 2 });
    pose(pal1, { t, x: bx + 4.5 - p * 4, z: -6.2, mood: 'happy', walk: 1, ry: -Math.PI / 2 });
    pose(crowd[2], { t, x: bx + 2.5, z: -7, mood: 'happy', arm: 'wave', ry: 0 });
    if (a.icon) card('p' + i, a.icon, hx + 1.2, 4.6, -3.6, 1.2, prog(L, .3, .8));
    if (a.label) label('l' + i, a.label, bx, 5.8, -6, .7, prog(L, .5, 1));
    cam(hx + 2.5, 3.6, 10.5, hx + .5, 2.2, -4);
  } else { // object
    pose(hero, { t, x: bx - 1.9, z: -3.2, mood, talk: speaking, arm: 'point', ry: .55, headY: .35 });
    pose(pal2, { t, x: bx + 3.4, z: -5.5, mood: 'shocked', ry: -.5, lookUp: -.2 });
    card('o' + i, a.icon, bx + .6, 3.4, -3.6, 2.4 + Math.sin(t * 2) * .05, prog(L, .05, .55));
    if (a.label) label('l' + i, a.label, bx + .6, 1.6, -3.0, .55, prog(L, .45, .9));
    cam(bx + .3 + p * .5, 2.6, 8.6 - p * 1.3, bx + .2, 2.6, -4);
  }
}

defineStyle({
  name: 'Block City 3D', font: '"Avenir Next", "Helvetica Neue", Arial, sans-serif', accent: '#ffe14d', palette: ['#ff6b5b', '#ffc24b', '#4f8dff', '#34c38f', '#ffffff'],
  iconLook: { mode: 'flat', line: '#23263a', lw: 5 },
  transition: 'soft', transitionTime: .3,
  headline: { fill: '#ffffff', size: 60, y: 270, weight: 800, spacing: 4, stroke: 'rgba(20,24,40,.55)', strokeW: 10 },
  caption: { fill: '#ffffff', hl: '#1d2033', hlBox: '#ffe14d', stroke: '#1d2033', strokeW: 14, weight: 800, y: 1520, size: 96 },
  ui: { handle: 'rgba(255,255,255,.85)', handleStroke: 'rgba(20,24,40,.5)', bar: '#ffe14d' },
  render3d(t, s, L, i) {
    DATA_T = t;
    PEOPLE.forEach(P => { P.g.visible = false; }); Object.values(SPR).forEach(sp => { sp.visible = false; });
    setSky((s.anim || {}).place);
    shot(s, L, t, i);
    const cx = camera.position.x; FRONT.forEach(o => { o.visible = Math.abs(o.position.x - cx) > 5.5; });
    renderer.render(scene, camera);
    ctx.drawImage(glc, 0, 0);
  },
});
