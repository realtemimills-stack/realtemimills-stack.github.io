// Olificec app check (GitHub Actions): real-browser screenshots for the app manifest + a 320px-wide layout check.
// Writes images/app/*.png and data/app-check.json. Uses the runner's Chrome; nothing paid.
const puppeteer = require('puppeteer-core');
const fs = require('fs');
const SITE = 'https://olificec.dpdns.org';
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const out = { checked: new Date().toISOString(), pages: {} };
  const shots = [
    ['screen-phone-home.png', '/', 540, 1170, 2], ['screen-phone-movies.png', '/movies.html', 540, 1170, 2], ['screen-wide-home.png', '/', 1280, 800, 1],
    ['check-320-movies.png', '/movies.html', 320, 1400, 1]];
  fs.mkdirSync('images/app', { recursive: true });
  for (const [name, path, w, h, dpr] of shots) {
    await page.setViewport({ width: w, height: h, deviceScaleFactor: 1, isMobile: w < 800, hasTouch: w < 800 });
    await page.goto(SITE + path + (path.includes('?') ? '&' : '?') + 'shot=' + Date.now(), { waitUntil: 'networkidle2', timeout: 60000 }).catch(() => {});
    await new Promise(r => setTimeout(r, 2500));
    await page.screenshot({ path: 'images/app/' + name });
  }
  for (const path of ['/', '/movies.html', '/app.html', '/lyrics-writer.html', '/movie/africa-screams-1949.html', '/news.html', '/artists.html']) {
    await page.setViewport({ width: 320, height: 800, isMobile: true, hasTouch: true });
    await page.goto(SITE + path + '?w320=' + Date.now(), { waitUntil: 'networkidle2', timeout: 60000 }).catch(() => {});
    await new Promise(r => setTimeout(r, 1500));
    out.pages[path] = await page.evaluate(() => {
      const tabs = document.querySelector('nav.tabs');
      const labels = tabs ? [].map.call(tabs.querySelectorAll('a'), a => ({ t: a.textContent.trim(), on: /\bon\b/.test(a.className), w: Math.round(a.getBoundingClientRect().width), clipped: a.scrollWidth > a.clientWidth + 1 })) : [];
      return { scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth, sideways: document.documentElement.scrollWidth > window.innerWidth + 1, tabs: labels,
               manifest: !!document.querySelector('link[rel=manifest]'), sw: 'serviceWorker' in navigator };
    });
  }
  const m = await page.goto(SITE + '/manifest.webmanifest?x=' + Date.now()); out.manifest = m ? m.status() : 0;
  out.swControlled = await page.evaluate(async () => { try { const r = await navigator.serviceWorker.getRegistration('/'); return !!r; } catch (e) { return false; } });
  fs.writeFileSync('data/app-check.json', JSON.stringify(out, null, 1) + '\n');
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})();
