// js_render.js — Puppeteer renderer
// npm install puppeteer  ပြီးမှ သုံးနိုင်သည်
const puppeteer = require('puppeteer');
const url = process.argv[2];
if (!url) { process.exit(1); }
(async () => {
    const browser = await puppeteer.launch({args: ['--no-sandbox']});
    const page = await browser.newPage();
    await page.goto(url, {waitUntil: 'networkidle2', timeout: 30000});
    const html = await page.content();
    console.log(html);
    await browser.close();
})();
