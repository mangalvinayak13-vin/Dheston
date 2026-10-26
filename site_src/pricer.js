// Fast-pricer, trading and evidence pages. Every word and number comes from assets/data/pricer.json (written by
// the build script from the stored result files); this module only lays it out and draws the charts.
// Same blocks, tokens and chart conventions as every other page, so all six themes style it.
import * as B from './blocks.js';
import { esc, scale, ticks } from './util.js';
import { registerChart } from './charts.js';

const f1 = v => (Math.round(v * 10) / 10).toString();
const L = (x1, y1, x2, y2, cls = 'grid', extra = '') => `<line x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}" class="${cls}" ${extra}/>`;
const T = (x, y, s, cls = '', anchor = 'start', extra = '') => `<text x="${f1(x)}" y="${f1(y)}" text-anchor="${anchor}" class="${cls}" ${extra}>${esc(s)}</text>`;
const R = (x, y, w, h, cls, extra = '') => `<rect x="${f1(x)}" y="${f1(y)}" width="${f1(Math.max(0, w))}" height="${f1(Math.max(0, h))}" class="${cls}" ${extra}/>`;
const Ci = (x, y, r, extra = '') => `<circle cx="${f1(x)}" cy="${f1(y)}" r="${r}" ${extra}/>`;
const PATH = pts => 'M' + pts.map(p => f1(p[0]) + ',' + f1(p[1])).join('L');
const lakh = v => `${v < 0 ? '−' : ''}Rs ${(Math.abs(v) / 1e5).toFixed(2)} lakh`;
const rsShort = v => (Math.abs(v) >= 1e7 ? `Rs ${(v / 1e7).toFixed(v >= 1e9 ? 0 : 1)} crore` : Math.abs(v) >= 1e5 ? `Rs ${(v / 1e5).toFixed(1)} lakh` : `Rs ${Math.round(v).toLocaleString('en-IN')}`);

// ------------------------------------------------------------------ charts
// error against training steps, one line per network type; ends labelled directly
registerChart('pxLearn', (w, o, ctx) => {
  const D = ctx.H.chartData.pxLearn, n = D.x.length;
  const h = o.h, narrow = w < 640, left = 64, right = narrow ? 118 : 250, top = 22, bottom = 62;
  const xs = scale(-0.25, n - 0.75, left, w - right), ymax = 0.04, ys = scale(0, ymax, h - bottom, top);
  let b = '';
  for (const v of ticks(0, ymax, 4)) b += L(left, ys(v), w - right, ys(v), v ? 'grid' : 'axis') + T(left - 10, ys(v) + 5, v.toFixed(2), '', 'end');
  D.x.forEach((lab, i) => { b += L(xs(i), h - bottom, xs(i), h - bottom + 6, 'axis') + T(xs(i), h - bottom + 24, lab, '', 'middle'); });
  b += T((left + w - right) / 2, h - 8, D.xlabel, '', 'middle', 'style="font-size:12.5px"');
  const sty = {
    a: 'class="c-model" style="stroke-width:3"', b: 'class="c-alt" style="stroke-width:3"',
    c: 'class="c-alt" style="stroke-width:2.6;stroke-dasharray:7 5"', d: 'style="fill:none;stroke:var(--ink);stroke-width:2.2;stroke-opacity:.6;stroke-dasharray:2 5;stroke-linecap:round"',
    e: 'style="fill:none;stroke:var(--ink);stroke-width:2.2;stroke-opacity:.6;stroke-dasharray:9 5"',
  };
  const ends = [];
  D.series.forEach(s => {
    const P = s.pts.map(([i, m]) => [xs(i), ys(Math.min(m, ymax))]);
    b += `<path d="${PATH(P)}" ${sty[s.k]} />`;
    s.pts.forEach(([i, m, sd], j) => {
      if (sd) b += L(xs(i), ys(Math.min(m + sd, ymax)), xs(i), ys(Math.max(m - sd, 0)), 'c-alt', 'style="stroke-width:1.6;opacity:.7"');
      b += Ci(P[j][0], P[j][1], 4.6, 'class="c-dot-mk"');
    });
    ends.push({ y: P.at(-1)[1], x: P.at(-1)[0], name: s.name, v: s.pts.at(-1)[1] });
  });
  // keep the right-hand labels from overlapping
  ends.sort((p, q) => p.y - q.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 17) ends[i].y = ends[i - 1].y + 17;
  ends.forEach(e => { b += T(e.x + 12, e.y + 5, narrow ? e.v.toFixed(4) : `${e.name}  ${e.v.toFixed(4)}`, 't-ink'); });
  b += T(14, 14, 'lower is better', '', 'start', 'style="font-size:12.5px"');
  return { h, body: b, label: `Mean implied-volatility error against training steps for ${D.series.map(s => s.name).join(', ')}`,
    hover: { xs: D.x.map((_, i) => xs(i)), x0: left, x1: w - right, top, bottom: h - bottom,
      html: i => `${D.x[i]} steps<br>` + D.series.map(s => { const p = s.pts.find(q => q[0] === i); return p ? `${esc(s.name)}: <b>${p[1].toFixed(4)}</b>` : ''; }).filter(Boolean).join('<br>') } };
});

// error by sigma2 bin on a log axis; trusted bins filled, fall-back bins red; the 2x-baseline limit dashed
registerChart('pxValid', (w, o, ctx) => {
  const D = ctx.H.chartData.pxValid, n = D.bins.length;
  const h = o.h, left = 66, right = 14, top = 26, bottom = 70;
  const lo = 0.005, hi = 20, ys = scale(lo, hi, h - bottom, top, true);
  const bw = (w - left - right) / n, xsb = i => left + bw * i;
  let b = '';
  for (const v of [0.01, 0.1, 1, 10]) b += L(left, ys(v), w - right, ys(v)) + T(left - 10, ys(v) + 5, String(v), '', 'end');
  b += L(left, h - bottom, w - right, h - bottom, 'axis');
  // the training range as a band
  const first = D.bins.findIndex(r => parseFloat(r[0].split('-')[1]) >= D.box[0]), last = D.bins.findIndex(r => parseFloat(r[0].split('-')[1]) >= D.box[1]);
  if (first >= 0 && last >= first) b += R(xsb(first), top, bw * (last - first + 1), h - bottom - top, 'c-area', 'style="opacity:.55"');
  D.bins.forEach((r, i) => {
    const y = ys(Math.min(Math.max(r[1], lo), hi));
    b += R(xsb(i) + 2, y, bw - 4, h - bottom - y, r[2] ? 'c-fill-model a-rise' : '', `${r[2] ? '' : 'style="fill:var(--down);opacity:.9"'} rx="2"`);
    const lab = r[0].replace('-', '–');
    if (bw >= 36 || i % 2 === 0) b += T(xsb(i) + bw / 2, h - bottom + 16, lab, '', 'end', `transform="rotate(-48 ${f1(xsb(i) + bw / 2)} ${f1(h - bottom + 16)})" style="font-size:11.5px"`);
  });
  b += L(left, ys(D.limit), w - right, ys(D.limit), 'c-alt', 'style="stroke-dasharray:5 5;stroke-width:1.8"');
  b += T(xsb(3) + 4, ys(0.2), `trust limit ${D.limit.toFixed(3)}`, 't-strong') + T(xsb(3) + 4, ys(0.2) + 19, '(twice the in-box error, dashed line)');
  b += T(14, 16, 'mean error, vol points (log scale)', '', 'start', 'style="font-size:12.5px"');
  b += T((left + w - right) / 2, h - 4, D.xlabel, '', 'middle', 'style="font-size:12.5px"');
  return { h, body: b, label: 'Mean error of the fast pricer by sigma2 bin on a log scale; bins from about 1 to 2.5 are within twice the in-box error',
    hover: { xs: D.bins.map((_, i) => xsb(i) + bw / 2), x0: left, x1: w - right, top, bottom: h - bottom,
      html: i => `sigma2 ${esc(D.bins[i][0])}: <b>${D.bins[i][1] < 0.1 ? D.bins[i][1].toFixed(3) : D.bins[i][1].toFixed(2)}</b> vol pts, ${D.bins[i][2] ? 'trusted' : 'use the exact pricer'}` } };
});

// total profit or loss per trading variant with its 95% interval
registerChart('pxPnl', (w, o, ctx) => {
  const D = ctx.H.chartData.pxPnl, rows = D.rows;
  const narrow = w < 640, labelW = narrow ? 128 : 290, rowH = 46, top = 34, bottom = 52;
  const h = top + rowH * rows.length + bottom;
  const lo = Math.min(0, ...rows.map(r => r.lo)) * 1.08, hi = Math.max(...rows.map(r => r.hi)) * 1.08;
  const xs = scale(lo, hi, labelW, w - 24);
  let b = '';
  for (const v of ticks(lo, hi, narrow ? 3 : 5)) b += L(xs(v), top - 6, xs(v), top + rowH * rows.length, v ? 'grid' : 'axis') + T(xs(v), top + rowH * rows.length + 22, `${v / 1e5}L`, '', 'middle');
  b += T((labelW + w - 24) / 2, h - 8, `${D.xlabel}  (L = lakh rupees)`, '', 'middle', 'style="font-size:12.5px"');
  rows.forEach((r, i) => {
    const yc = top + rowH * i + rowH / 2;
    b += T(0, yc + 5, narrow ? r.name.split(':')[0] : `${r.tag === 'next-day' ? 'Next day · ' : 'Same close · '}${r.name}`, 't-ink', 'start', narrow ? 'style="font-size:12px"' : '');
    const bh = rowH * 0.46, x0 = xs(0), x1 = xs(r.total);
    b += R(Math.min(x0, x1), yc - bh / 2, Math.abs(x1 - x0), bh, r.total >= 0 ? 'c-fill-model a-grow' : '', `${r.total >= 0 ? '' : 'style="fill:var(--down)"'} rx="3" style="--i:${i}"`);
    b += L(xs(r.lo), yc, xs(r.hi), yc, 'c-alt', 'style="stroke-width:2.2"') + L(xs(r.lo), yc - 7, xs(r.lo), yc + 7, 'c-alt', 'style="stroke-width:2.2"') + L(xs(r.hi), yc - 7, xs(r.hi), yc + 7, 'c-alt', 'style="stroke-width:2.2"');
    b += T(xs(r.hi) + 8, yc + 5, lakh(r.total), 't-strong', 'start', narrow ? 'style="font-size:12px"' : '');
  });
  return { h, body: b, label: 'Total profit or loss by trading variant, 2022 to 2026, with 95% intervals' };
});

// the Rs 1 lakh back-test over the whole history: two account curves, development years shaded, the single-trade collapse marked
const equity = key => (w, o, ctx) => {
  const D = ctx.H.chartData[key], n = D.a.length, hasB = !!(D.b && D.b.length), hasDev = D.devEnd != null, hasMark = !!D.mark;
  const h = o.h, narrow = w < 640, left = narrow ? 46 : 58, right = narrow ? 14 : 24, top = 34, bottom = narrow ? 72 : 44;
  const xs = i => left + (w - left - right) * i / (n - 1);
  const all = hasB ? D.a.concat(D.b.filter(v => v != null)) : D.a;
  const lo = Math.min(0, ...all) * 1.12, hi = Math.max(...all) * 1.1, ys = scale(lo, hi, h - bottom, top);
  let b = '';
  if (hasDev) b += R(xs(0), top, xs(D.devEnd) - xs(0), h - bottom - top, 'c-area', 'style="opacity:.45"');
  for (const v of ticks(lo, hi, 5)) b += L(left, ys(v), w - right, ys(v), v ? 'grid' : 'axis') + T(left - 8, ys(v) + 5, String(+v.toFixed(1)), '', 'end');
  b += T(10, 16, 'account value, Rs lakh', '', 'start', 'style="font-size:12.5px"');
  D.years.forEach(([i, lab], k) => {
    const nxt = D.years[k + 1];
    if (nxt && xs(nxt[0]) - xs(i) < 36) return;                       // the part-year at the start would sit on top of the next label
    if (!narrow || (D.years.length - 1 - k) % 2 === 0) b += L(xs(i), h - bottom, xs(i), h - bottom + 6, 'axis') + T(xs(i), h - bottom + 22, lab, '', 'middle');
  });
  b += L(left, ys(1), w - right, ys(1), 'c-alt', 'style="stroke-dasharray:4 5;stroke-width:1.4;opacity:.8"') + T(w - right - 4, ys(1) - 6, 'start: Rs 1 lakh', '', 'end', 'style="font-size:12px"');
  if (hasDev) { b += T(xs(0) + 8, top + 16, D.devLabel, 't-ink', 'start', 'style="font-size:12.5px"'); b += T(xs(D.devEnd) + 8, top + 16, D.testLabel, 't-ink', 'start', 'style="font-size:12.5px"'); }
  b += `<path d="${PATH(D.a.map((v, i) => [xs(i), ys(v)]))}" class="c-model" style="stroke-width:2.4" />`;
  let seg = [];
  if (hasB) {
    D.b.forEach((v, i) => { if (v == null) { if (seg.length > 1) b += `<path d="${PATH(seg)}" class="c-alt" style="stroke-width:2.4;stroke-dasharray:6 4" />`; seg = []; } else seg.push([xs(i), ys(v)]); });
    if (seg.length > 1) b += `<path d="${PATH(seg)}" class="c-alt" style="stroke-width:2.4;stroke-dasharray:6 4" />`;
  }
  if (hasMark) {
    const m = D.mark; // the collapse day
    b += L(xs(m.i), top + 26, xs(m.i), h - bottom, 'c-alt', 'style="stroke:var(--down);stroke-width:1.6;stroke-dasharray:3 3"');
    const tx = Math.min(Math.max(xs(m.i), left + 120), w - right - 120);
    m.label.forEach((s, k) => { b += T(tx, top + 40 + k * 17, s, 't-ink', 'middle', 'style="font-size:12.5px"'); });
  }
  if (D.ruin >= 0) b += `<g class="c-ruin" style="stroke:var(--down);stroke-width:2.6">${L(xs(D.ruin) - 6, ys(0) - 6, xs(D.ruin) + 6, ys(0) + 6, '', 'style="stroke:var(--down);stroke-width:2.6"')}${L(xs(D.ruin) - 6, ys(0) + 6, xs(D.ruin) + 6, ys(0) - 6, '', 'style="stroke:var(--down);stroke-width:2.6"')}</g>`;
  const ly = h - 6;
  b += `<g>${L(left, ly - 4, left + 22, ly - 4, 'c-model', 'style="stroke-width:3"')}${T(left + 28, ly, D.nameA, 't-ink', 'start', 'style="font-size:12.5px"')}</g>`;
  const bx = narrow ? 0 : Math.round(D.nameA.length * 6.8 + 52);
  if (hasB) b += `<g>${L(left + bx, ly - 4 - (narrow ? 20 : 0), left + bx + 22, ly - 4 - (narrow ? 20 : 0), 'c-alt', 'style="stroke-width:3;stroke-dasharray:6 4"')}${T(left + bx + 28, ly - (narrow ? 20 : 0), D.nameB, 't-ink', 'start', 'style="font-size:12.5px"')}</g>`;
  return { h, body: b, label: 'Rs 1 lakh back-test of the same-close rich/cheap signal, 2016 to 2026, two position-sizing rules; development years shaded; one short call on 19 September 2019 ruins the second rule',
    hover: { xs: D.a.map((_, i) => xs(i)), x0: left, x1: w - right, top, bottom: h - bottom,
      html: i => `${D.dates[i]}<br>${esc(D.nameA)}: <b>${lakh(D.a[i])}</b>${hasB ? `<br>${esc(D.nameB)}: <b>${D.b[i] == null ? 'ruined' : lakh(D.b[i])}</b>` : ''}` } };
};
registerChart('pxEquity', equity('pxEquity'));
registerChart('pxEquityTest', equity('pxEquityTest'));

// final equity against the share of each winning day's profit banked; a ruined account counts as zero and sits on the floor
registerChart('pxBank', (w, o, ctx) => {
  const D = ctx.H.chartData.pxBank, n = D.x.length;
  const h = o.h, narrow = w < 640, left = narrow ? 56 : 74, right = narrow ? 14 : 24, top = 30, bottom = 54;
  const z = v => (v <= 0 ? 0 : Math.log10(1 + v));                    // 0 = ruined (Rs 0); 5 = Rs 1 lakh; 7 = Rs 1 crore
  const zs = D.y.map(z), hi = Math.ceil(Math.max(...zs) + 0.4), ys = scale(0, hi, h - bottom, top), xs = scale(0, 100, left, w - right);
  let b = '';
  const lab = { 0: 'ruined (Rs 0)', 3: 'Rs 1,000', 5: 'Rs 1 lakh', 7: 'Rs 1 crore', 9: 'Rs 100 crore', 11: 'Rs 1 lakh crore' };
  for (let v = 0; v <= hi; v += 1) if (v in lab) b += L(left, ys(v), w - right, ys(v), v ? 'grid' : 'axis') + T(left - 8, ys(v) + 5, lab[v], '', 'end', 'style="font-size:12px"');
  for (let v = 0; v <= 100; v += 20) b += L(xs(v), h - bottom, xs(v), h - bottom + 6, 'axis') + T(xs(v), h - bottom + 22, `${v}%`, '', 'middle');
  b += T((left + w - right) / 2, h - 8, D.xlabel, '', 'middle', 'style="font-size:12.5px"');
  b += L(left, ys(z(1e5)), w - right, ys(z(1e5)), 'c-alt', 'style="stroke-dasharray:4 5;stroke-width:1.4;opacity:.8"');
  b += `<path d="${PATH(zs.map((v, i) => [xs(D.x[i]), ys(v)]))}" class="c-model" style="stroke-width:2.8" />`;
  const ru = D.x.filter((_, i) => D.y[i] <= 0);
  if (ru.length) b += R(xs(0), ys(0) - 10, xs(Math.max(...ru)) - xs(0), 10, '', 'style="fill:var(--down);opacity:.85" rx="2"') + T(xs(0) + 6, ys(0) - 16, 'account ruined', 't-ink', 'start', 'style="font-size:12px"');
  b += T(10, 16, 'final account value (log scale)', '', 'start', 'style="font-size:12.5px"');
  return { h, body: b, label: 'Final account value against the share of each winning day\'s profit banked, on a log scale; below about 9% banked the account is ruined',
    hover: { xs: D.x.map(v => xs(v)), x0: left, x1: w - right, top, bottom: h - bottom,
      html: i => `${D.x[i]}% banked: <b>${D.y[i] <= 0 ? 'ruined' : rsShort(D.y[i])}</b><br>max drawdown ${D.dd[i].toFixed(0)}%` } };
});


// total profit against the trading cost per side, one line per entry rule, with the 95% interval at each cost; the assumed 2% marked
registerChart('pxCost', (w, o, ctx) => {
  const D = ctx.H.chartData.pxCost;
  const h = o.h, narrow = w < 640, left = narrow ? 52 : 66, right = narrow ? 16 : 24, top = 28, bottom = narrow ? 112 : 80;
  const all = D.series.flatMap(s => s.pts.flatMap(p => [p[2], p[3]])).map(v => v / 1e5);
  const lo = Math.min(0, ...all) * 1.08, hi = Math.max(...all) * 1.06;
  const xs = scale(0, Math.max(...D.x), left, w - right), ys = scale(lo, hi, h - bottom, top);
  let b = '';
  for (const v of ticks(lo, hi, 5)) b += L(left, ys(v), w - right, ys(v), v ? 'grid' : 'axis') + T(left - 8, ys(v) + 5, String(+v.toFixed(1)), '', 'end');
  b += T(10, 16, 'total profit at Rs 5,000 a day, Rs lakh', '', 'start', 'style="font-size:12.5px"');
  D.x.forEach(c => { b += L(xs(c), h - bottom, xs(c), h - bottom + 6, 'axis') + T(xs(c), h - bottom + 22, `${c}%`, '', 'middle'); });
  b += T((left + w - right) / 2, h - bottom + 42, D.xlabel, '', 'middle', 'style="font-size:12.5px"');
  b += L(xs(D.assumed), top, xs(D.assumed), h - bottom, 'c-alt', 'style="stroke-dasharray:4 5;stroke-width:1.4;opacity:.8"') + T(xs(D.assumed) + 6, top + 12, `${D.assumed}% assumed`, '', 'start', 'style="font-size:12px"');
  const sty = { a: 'class="c-model" style="stroke-width:3"', b: 'class="c-alt" style="stroke-width:3"', c: 'style="fill:none;stroke:var(--ink);stroke-width:2.4;stroke-opacity:.65;stroke-dasharray:7 5"' };
  D.series.forEach((s, k) => {
    b += `<path d="${PATH(s.pts.map(p => [xs(p[0]), ys(p[1] / 1e5)]))}" ${sty[s.k]} />`;
    s.pts.forEach(p => { b += L(xs(p[0]) + (k - 1) * 4, ys(p[2] / 1e5), xs(p[0]) + (k - 1) * 4, ys(p[3] / 1e5), 'c-alt', 'style="stroke-width:1.6;opacity:.55"') + Ci(xs(p[0]), ys(p[1] / 1e5), 4, 'class="c-dot-mk"'); });
  });
  const ly = h - (narrow ? 44 : 14);
  D.series.forEach((s, k) => {
    const x0 = narrow ? left : left + k * Math.round((w - left - right) / 3), y0 = narrow ? ly + k * 18 : ly;
    b += `<line x1="${f1(x0)}" y1="${f1(y0 - 4)}" x2="${f1(x0 + 22)}" y2="${f1(y0 - 4)}" ${sty[s.k]} />` + T(x0 + 28, y0, s.name, 't-ink', 'start', 'style="font-size:12px"');
  });
  return { h, body: b, label: 'Total profit at Rs 5,000 a day against the trading cost per side for same-close entry (20 and 50 contracts a day) and next-day entry, with 95% intervals',
    hover: { xs: D.x.map(c => xs(c)), x0: left, x1: w - right, top, bottom: h - bottom,
      html: i => `${D.x[i]}% per side<br>` + D.series.map(s => { const p = s.pts[i]; return `${esc(s.name)}: <b>${lakh(p[1])}</b> (${lakh(p[2])} to ${lakh(p[3])})`; }).join('<br>') } };
});

// ------------------------------------------------------------------ section builders
const figure = (s, ctx) => {
  const f = s.fig;
  ctx.H.chartData ??= {};
  ctx.H.chartData[f.name] = s.data;
  return `<figure class="fig"><figcaption class="fig-t">${esc(f.title)}</figcaption>${B.chart(f.name, f.h)}${f.cap ? `<p class="fig-cap">${esc(f.cap)}</p>` : ''}</figure>`;
};
const table = tb => `<div class="s-scroll-x"><table class="b-tb b-data"><caption class="vh">${esc(tb.cap || '')}</caption><thead><tr>${tb.cols.map(c => `<th scope="col">${esc(c)}</th>`).join('')}</tr></thead><tbody>${
  tb.rows.map(r => `<tr>${r.map((c, i) => (i ? `<td class="num">${esc(c)}</td>` : `<th scope="row" class="b-wrap">${esc(c)}</th>`)).join('')}</tr>`).join('')}</tbody></table></div>${tb.cap ? `<p class="fig-cap">${esc(tb.cap)}</p>` : ''}`;

function toSection(s, ctx) {
  if (s.kind === 'head') return s;
  let body = '';
  if (s.paras) body += s.paras.map(p => `<p class="s-lead">${esc(p)}</p>`).join('');
  if (s.fig) body += figure(s, ctx);
  if (s.fig2) body += figure({ fig: s.fig2, data: s.data2 }, ctx);
  if (s.nums) body += `<div class="s-nums">${B.nums(s.nums)}</div>`;
  if (s.table) body += table(s.table);
  if (s.table2) body += table(s.table2);
  if (s.bullets) body += B.bulletList(s.bullets);
  if (s.links) body += `<p class="s-more">${s.links.map(([href, label], i) => `<a class="btn ${i ? 'ghost' : ''}" href="${href}">${esc(label)}</a>`).join(' ')}</p>`;
  return { key: s.key, title: s.title, ico: s.ico, size: s.size || 'full', accent: s.accent, lead: s.lead, fine: s.fine, body };
}

const label = { good: 'Good news', mixed: 'Mixed', bad: 'Bad news' };
function resultsTable(R) {
  return `<p class="b-dir-note">▲ means a higher number is better news, ▼ a lower one.</p><div class="s-scroll-x"><table class="b-tb b-results"><caption class="vh">Every result</caption><thead><tr>${R.cols.map(c => `<th scope="col">${esc(c)}</th>`).join('')}</tr></thead><tbody>${
    R.rows.map(([n, v, w, verdict, dir]) => `<tr><th scope="row">${esc(n)}</th><td class="num b-val">${esc(v)}${B.better(dir)}</td><td class="b-wrap">${esc(w)}</td><td><span class="b-verdict b-v-${verdict}">${label[verdict]}</span></td></tr>`).join('')}</tbody></table></div>`;
}

// page -> sections. `base()` returns the page's own sections so the extra material is added around them.
export function extraSections(page, ctx, base) {
  const H = ctx.H;
  if (!H) return null;
  const limitsBlock = (key, bullets) => toSection({ key, title: H.limitsTitle, ico: 'about', size: 'full', bullets, links: [['trading.html', 'Everything we also tested'], ['results.html', 'The full evidence table']] }, ctx);
  switch (page) {
    case 'networks': return H.networks.map(s => toSection(s, ctx));
    case 'trading': return H.trading.map(s => toSection(s, ctx));
    // Home: the answer, the headline panel, the 3D demonstration and the key numbers, then the limits
    case 'home': {
      const secs = base().filter(s => s.key !== 'journey' && s.key !== 'done');
      const i = secs.findIndex(s => s.key === 'hero');
      secs.splice(i + 1, 0, toSection({ ...H.home.panel, links: H.home.panel.links }, ctx));
      secs.push(limitsBlock('limits-home', H.limitsHome));
      return secs;
    }
    // Live prices: the page loads the live NIFTY chain and, when the feed is off, keeps the saved chain on the page; say which is which, up front
    case 'model': {
      const secs = base();
      const i = secs.findIndex(s => s.key === 'top');
      secs.splice(i + 1, 0, toSection(H.live, ctx));
      return secs;
    }
    // Results = the evidence page: the records, every number (strongest first), then the rest of the evidence and the limits
    case 'results': {
      const secs = base();
      const i = secs.findIndex(s => s.key === 'top');
      secs.splice(i + 1, 0,
        { ...toSection(H.records, ctx), glass: true },
        { key: 'v2', kind: 'head', level: 2, title: H.results.head, lead: H.results.lead },
        { key: 'v2-table', title: 'Result by result', ico: 'results', size: 'full', glass: true, body: resultsTable(H.results.table) },
        { key: 'v1', kind: 'head', level: 2, title: H.results.moreHead, lead: H.results.moreLead });
      secs.push({ ...limitsBlock('limits2', H.limits), glass: true });
      return secs;
    }
    default: return null;
  }
}
