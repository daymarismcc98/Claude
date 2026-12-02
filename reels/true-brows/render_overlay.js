// usage: node render_overlay.js <outdir> [t1,t2,...]   (no times = all frames)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const DIR = __dirname, FPS = 30, DUR = 43.0;
const out = process.argv[2]; const times = process.argv[3] ? process.argv[3].split(',').map(Number) : null;
fs.mkdirSync(out, { recursive: true });
const logo = fs.readFileSync(path.join(DIR, 'brand/logo_horiz.svg'), 'utf8').replace('<path', '<path fill="#fff"');
const cap = JSON.parse(fs.readFileSync(path.join(DIR, 'captions.json'), 'utf8')).chunks;
let html = fs.readFileSync(path.join(DIR, 'overlay.html'), 'utf8')
  .replace('__LOGO_H__', logo).replace('__CAPTIONS__', JSON.stringify(cap)).replace('__DUR__', String(DUR));
const built = path.join(DIR, 'overlay_built.html'); fs.writeFileSync(built, html);
(async () => {
  const browser = await chromium.launch();
  const jobs = times ? times.map((t, i) => ({ t, name: `t_${t.toFixed(2)}.png` }))
                     : Array.from({ length: Math.round(DUR * FPS) }, (_, i) => ({ t: i / FPS, name: `${String(i).padStart(5, '0')}.png` }));
  const W = times ? 1 : 4; let next = 0;
  await Promise.all(Array.from({ length: W }, async () => {
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
    await page.goto('file://' + built); await page.evaluate(() => document.fonts.ready);
    while (next < jobs.length) {
      const j = jobs[next++];
      await page.evaluate(t => window.render(t), j.t);
      await page.screenshot({ path: path.join(out, j.name), omitBackground: true });
    }
  }));
  await browser.close();
})();
