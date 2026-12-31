// Measure where every image of the README lies on GitHub's 846 px column, for .github/scripts/flow.py.
// Usage: node layout.mjs <README rendered as a page, 846 px wide inside> <page.json>     (needs puppeteer-core and Chrome)
import puppeteer from 'puppeteer-core';
import fs from 'fs';
import path from 'path';
import { pathToFileURL } from 'url';
const [, , page, out] = process.argv;
const b = await puppeteer.launch({ channel: 'chrome', headless: true, args: ['--allow-file-access-from-files'] });
const p = await b.newPage();
await p.setViewport({ width: 1100, height: 1000 });
await p.goto(pathToFileURL(path.resolve(page)).href);
await new Promise(r => setTimeout(r, 1500));
const where = await p.evaluate(() => {
  const s = getComputedStyle(document.body), o = document.body.getBoundingClientRect();
  const x0 = o.left + parseFloat(s.paddingLeft) + parseFloat(s.borderLeftWidth), y0 = o.top + parseFloat(s.paddingTop);
  return Object.fromEntries([...document.images].map(i => {
    const r = i.getBoundingClientRect(), c = getComputedStyle(i), l = parseFloat(c.paddingLeft), e = parseFloat(c.paddingRight);
    const name = i.getAttribute('src').split('/').pop().replace(/(-dark|-light)?\.svg$/, '');
    return [name, [r.left + l - x0, r.top - y0, r.width - l - e].map(v => Math.round(v * 10) / 10)];
  }));
});
fs.writeFileSync(out, '{\n' + Object.entries(where).map(([k, v]) => `  "${k}": ${JSON.stringify(v)}`).join(',\n') + '\n}\n');
console.log(fs.readFileSync(out, 'utf8'));
await b.close();
