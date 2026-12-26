const { chromium } = require('playwright'), path = require('path');
(async () => { const [dir, scale = 1, list = '1,2,3,4'] = process.argv.slice(2), b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1290, height: 2796 }, deviceScaleFactor: +scale });
  for (const n of list.split(',')) { await p.goto('file://' + path.resolve(__dirname, 'html/store.html') + '?n=' + n); await p.evaluate(() => document.fonts.ready); await p.screenshot({ path: `${dir}/${n}.png` }); } await b.close(); })();
