// usage: node render_v5.js <timeline.json> <outdir> [t1,t2,...]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const DIR = __dirname, FPS = 30;
const tl = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = process.argv[3]; const times = process.argv[4] ? process.argv[4].split(',').map(Number) : null;
fs.mkdirSync(out, { recursive: true });
const logo = fs.readFileSync(path.join(DIR, '../brand/logo_horiz.svg'), 'utf8').replace('<path', '<path fill="#fff"');
const html = fs.readFileSync(path.join(DIR, 'overlay_v5.html'), 'utf8').replace('__LOGO_H__', logo).replace('__TIMELINE__', JSON.stringify(tl));
const built = path.join(DIR, 'overlay_v5_built_' + tl.version + '.html'); fs.writeFileSync(built, html);
(async () => {
  const browser = await chromium.launch();
  const jobs = times ? times.map(t => ({ t, name: `t_${t.toFixed(2)}.png` }))
    : Array.from({ length: Math.round(tl.dur * FPS) }, (_, i) => ({ t: i / FPS, name: `${String(i).padStart(5, '0')}.png` }));
  const W = times ? 1 : 4; let next = 0;
  await Promise.all(Array.from({ length: W }, async () => {
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
    page.on('pageerror', e => console.error('PAGE ERROR', e.message));
    await page.goto('file://' + built); await page.evaluate(() => document.fonts.ready);
    while (next < jobs.length) { const j = jobs[next++];
      await page.evaluate(t => window.render(t), j.t);
      await page.screenshot({ path: path.join(out, j.name), omitBackground: true }); }
  }));
  await browser.close();
})();
