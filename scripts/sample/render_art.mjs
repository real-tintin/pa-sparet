// Turn the drawings in art/ into PNG files for the sample game. Run by make.sh.
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const { chromium } = createRequire('/tests/e2e/')('@playwright/test');
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 800, height: 600 } });
for (const file of readdirSync('/sample/art')) {
  const svg = readFileSync(`/sample/art/${file}`, 'utf8');
  await page.setContent(`<style>body{margin:0}svg{display:block}</style>${svg}`);
  const name = createHash('md5').update(file.replace('.svg', '')).digest('hex');
  await page.screenshot({ path: `/out/${name}.png` });
  console.log(file, `${name}.png`);
}
await browser.close();
