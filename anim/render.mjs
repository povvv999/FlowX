#!/usr/bin/env node
// render.mjs - draw a FlowX animation frame by frame in Chrome and encode it.
// Adapted from iart-ai/javascript-animation-skills scripts/render.mjs (MIT, see LICENSE-render.txt).
//
//   node render.mjs anim.json out.mp4                 silent H.264 video (make_video.py adds the audio)
//   node render.mjs anim.json shot --stills 1s,5s     -> shot-0030.jpg shot-0150.jpg
//
// anim.json is window.DATA (style, total, fps, handle, scenes...). Needs playwright-core (npm i) and Chrome.
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const [dataPath, out] = args;
const opt = n => { const i = args.indexOf(n); return i < 0 ? undefined : args[i + 1]; };
if (!dataPath || !out) { console.error('usage: node render.mjs anim.json out.mp4 [--stills 1s,5s]'); process.exit(1); }
const data = JSON.parse(readFileSync(dataPath, 'utf8'));

let browser;
try { browser = await chromium.launch({ channel: 'chrome' }); } catch { browser = await chromium.launch(); }
const page = await browser.newPage({ viewport: { width: 540, height: 960 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
await page.addInitScript(d => { window.DATA = d; }, data);
await page.goto('file://' + resolve(here, 'player.html') + '?render');
await page.evaluate(() => window.READY);
const info = await page.evaluate(() => ({ FRAMES: window.FRAMES, FPS: window.FPS, ok: typeof window.draw === 'function' && !!window.STYLE }));
if (!info.ok) { console.error('animation page failed to load', errors); await browser.close(); process.exit(1); }

const jpg = async f => Buffer.from(await page.evaluate(f => { window.draw(f); return document.querySelector('canvas').toDataURL('image/jpeg', 0.92).split(',')[1]; }, f), 'base64');

if (opt('--stills')) {
  for (const v of opt('--stills').split(',')) {
    const f = Math.min(info.FRAMES - 1, v.trim().endsWith('s') ? Math.round(parseFloat(v) * info.FPS) : Number(v));
    const file = `${out}-${String(f).padStart(4, '0')}.jpg`; writeFileSync(file, await jpg(f)); console.log(file);
  }
} else {
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(info.FPS), '-c:v', 'mjpeg', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-crf', '19', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  let done = false, code = null; const closed = new Promise(r => ff.on('close', c => { done = true; code = c; r(); }));
  ff.stdin.on('error', () => {});
  for (let f = 0; f < info.FRAMES; f++) {
    if (done) break;
    if (!ff.stdin.write(await jpg(f))) await Promise.race([new Promise(r => ff.stdin.once('drain', r)), closed]);
    if (f % (info.FPS * 10) === 0) console.log(`  frame ${f}/${info.FRAMES}`);
  }
  ff.stdin.end(); await closed;
  if (code !== 0) { console.error('ffmpeg failed'); await browser.close(); process.exit(1); }
}
if (errors.length) { console.error('page errors:', errors.slice(0, 5)); await browser.close(); process.exit(2); }
await browser.close();
