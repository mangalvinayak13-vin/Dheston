// Headless-Chrome check of the fresh sites: console errors, horizontal overflow, charts drawn, and screenshots.
//   node site_src/site_check.mjs <base-url> <out-dir> [shots]      e.g.  node site_src/site_check.mjs http://localhost:8771 /tmp/shots nb
// Reports per page x theme x mode x width.  With a 3rd argument, also saves a full-page PNG for the first theme in each config.
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';

const BASE = process.argv[2] || 'http://localhost:8771', OUT = process.argv[3] || '/tmp/site-shots', TAG = process.argv[4] || '';
const PAGES = (process.env.PAGES || 'index.html,model.html,networks.html,trading.html,results.html,how-it-works.html,team.html,references.html,surface.html').split(',');
const THEMES = (process.env.THEMES || 'ferro,springboard').split(',');
const CONFIGS = [{ w: 1440, h: 900, mobile: false, mode: 'light' }, { w: 1440, h: 900, mobile: false, mode: 'dark' }, { w: 390, h: 844, mobile: true, mode: 'light' }, { w: 390, h: 844, mobile: true, mode: 'dark' }];
const PORT = 9340 + Math.floor(Math.random() * 40);
mkdirSync(OUT, { recursive: true });
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=/tmp/dh-chk-${Date.now()}`, '--force-prefers-reduced-motion', 'about:blank'], { stdio: 'ignore' });
let ws, id = 0; const pend = new Map(), logs = [];
for (let i = 0; i < 60 && !ws; i++) {
  try { const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); const p = l.find(t => t.type === 'page'); if (p) ws = new WebSocket(p.webSocketDebuggerUrl); } catch {}
  await sleep(250);
}
if (ws.readyState !== WebSocket.OPEN) await new Promise(r => ws.addEventListener('open', r, { once: true }));
ws.addEventListener('message', e => {
  const m = JSON.parse(e.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); return; }
  if (m.method === 'Runtime.exceptionThrown') logs.push('EXC ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text).split('\n')[0].slice(0, 200));
  if (m.method === 'Runtime.consoleAPICalled' && ['error', 'assert'].includes(m.params.type)) logs.push('ERR ' + m.params.args.map(a => a.value ?? a.description).join(' ').slice(0, 200));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error' && !/\/api\//.test(m.params.entry.url || m.params.entry.text)) logs.push('LOG ' + m.params.entry.text.slice(0, 120) + ' ' + (m.params.entry.url || '').slice(-60));
});
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async x => (await send('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable');
let bad = 0, n = 0;
for (const c of CONFIGS) {
  await send('Emulation.setDeviceMetricsOverride', { width: c.w, height: c.h, deviceScaleFactor: 1, mobile: c.mobile });
  for (const t of THEMES) for (const f of PAGES) {
    logs.length = 0; n++;
    const url = f === 'surface.html' ? `${BASE}/${f}` : `${BASE}/${f}?theme=${t}&mode=${c.mode}`;
    const standalone = f === 'surface.html';
    for (let attempt = 0; attempt < 3; attempt++) {                      // the plain preview server sometimes resets the first connection: retry the load
      logs.length = 0;
      await send('Page.navigate', { url });
      let ok = false;
      for (let i = 0; i < 50; i++) { if (standalone ? await ev("document.readyState==='complete'") : await ev("document.body && document.body.dataset.ready === '1'")) { ok = true; break; } await sleep(150); }
      if (ok) break;
    }
    await sleep(900);
    const r = await ev(`(() => { const vw = document.documentElement.clientWidth, sw = document.documentElement.scrollWidth;
      const off = sw > vw + 1 ? [...document.querySelectorAll('body *')].filter(e => { const b = e.getBoundingClientRect(); return b.right > vw + 1 && getComputedStyle(e).position !== 'fixed'; })
        .filter(e => !e.closest('.s-scroll-x, .b-scroll-x, .tick, .tick-view, .gl-links, .b-eqn, svg text'))  .sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right).slice(0, 4).map(e => (typeof e.className === 'string' && e.className ? e.className.split(' ')[0] : e.tagName) + ':' + Math.round(e.getBoundingClientRect().right)) : [];
      return { sw, vw, off, charts: document.querySelectorAll('.chart[data-chart]').length, drawn: document.querySelectorAll('.chart[data-chart] svg').length, h: document.documentElement.scrollHeight, title: document.title,
        wordHits: [...new Set((document.title + ' ' + (() => { const c = document.body.cloneNode(true); c.querySelectorAll('[class*=tick]').forEach(e => e.remove()); return c.textContent; })() + ' ' + [...document.querySelectorAll('meta[name=description],img[alt],[aria-label]')].map(e => e.content || e.alt || e.getAttribute('aria-label')).join(' ')).match(/2\\.0|\\bv2\\b|\\bv1\\b|DH ?[12]|\\b1\\.0\\b|\\bversions?\\b|upgrad\\w*|\\boriginal\\b|first-round|first round/gi) || [])],
        placeholders: (document.body.innerText.match(/\\[(Name|Role|Supervisor|Event|College)[^\\]]*\\]/g) || []).length }; })()`);
    const problems = [];
    if (logs.length) problems.push('console: ' + [...new Set(logs)].slice(0, 3).join(' | '));
    if (r.off.length || r.sw > r.vw + 1) problems.push(`overflow ${r.sw}>${r.vw} ${r.off.join(' ')}`);
    if (r.charts !== r.drawn) problems.push(`charts ${r.drawn}/${r.charts}`);
    if (r.placeholders) problems.push('placeholder text');
    if (r.wordHits.length) problems.push('public wording: ' + r.wordHits.join(', '));
    if (problems.length) { bad++; console.log(`${f} ${t} ${c.mode} ${c.w}px: ${problems.join(' ; ')}`); }
    if (TAG && t === THEMES[0] && !standalone) {
      const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: c.w, height: Math.min(r.h, 9000), scale: 1 } });
      writeFileSync(`${OUT}/${TAG}-${f.replace('.html', '')}-${c.mobile ? 'm' : 'd'}-${c.mode}.png`, Buffer.from(shot.result.data, 'base64'));
    }
  }
}
console.log(`checked ${n} renders, ${bad} with problems`);
ws.close(); chrome.kill();
