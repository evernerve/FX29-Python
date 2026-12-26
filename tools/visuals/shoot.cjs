// node shoot.cjs OUTDIR t1,t2,...          stills to look at
// node shoot.cjs OUTDIR all PART PARTS [FIRST LAST]   every frame at 60 fps, split over several browsers
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => {
  const [dir, what, part = 0, parts = 1, first = 0, last = 0] = process.argv.slice(2); fs.mkdirSync(dir, { recursive: true });
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  p.on('pageerror', e => console.log('PAGE', e.message));
  await p.goto('file://' + path.resolve(__dirname, 'html/film.html')); await p.evaluate(() => document.fonts.ready);
  const n = Math.round(await p.evaluate(() => DUR) * 60);
  const all = [...Array(+last || n).keys()].slice(+first);
  const list = what === 'all' ? all.filter((_, i) => i % parts == part) : what.split(',').map(t => Math.round(t * 60));
  for (const f of list) { await p.evaluate(t => seek(t), f / 60).catch(e => console.log(f, e.message.split('\n')[0])); await p.screenshot({ path: `${dir}/f${String(f).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 96 }); }
  await b.close();
})();
