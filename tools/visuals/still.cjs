// Renders an HTML page to PNG in each theme it is asked for.
// node still.cjs page.html out-name 1600x900 [light,dark] [scale=2]   ->  out-name-light.png, out-name-dark.png
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [page, out, size, themes = 'light,dark', scale = '2'] = process.argv.slice(2);
  const [width, height] = size.split('x').map(Number);
  const browser = await chromium.launch();
  for (const theme of themes.split(',')) {
    const p = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: Number(scale) });
    await p.goto('file://' + path.resolve(page));
    await p.evaluate((t) => { document.documentElement.dataset.theme = t; return document.fonts.ready; }, theme);
    // Text that spills out of its box is the most common fault in a diagram, so say so.
    const spills = await p.evaluate(() => [...document.querySelectorAll('.node, h1, .lead, .note')]
      .filter((e) => { const r = e.getBoundingClientRect(); return e.scrollWidth > e.clientWidth + 1 || r.right > innerWidth || r.bottom > innerHeight || r.left < 0; })
      .map((e) => e.textContent.trim().slice(0, 50)));
    if (spills.length) console.warn(theme, 'overflows:', spills);
    await p.screenshot({ path: `${out}-${theme}.png` });
  }
  await browser.close();
})();
