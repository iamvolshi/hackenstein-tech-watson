import { chromium } from '@playwright/test';

async function main() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on('pageerror', err => errors.push(err.message));
  
  await page.goto('https://sherlock-xprize.web.app', { waitUntil: 'networkidle', timeout: 30000 });
  await page.waitForTimeout(3000);
  
  console.log('ERRORS:', errors.length ? errors[0] : '(none)');
  
  const state = await page.evaluate(() => ({
    hasMark: !!document.querySelector('.header-mark'),
    hasProfileBtn: !!document.getElementById('profile-btn'),
    hasOldLogo: !!document.querySelector('.header-logo'),
    hasOldLogin: !!document.getElementById('google-login-btn'),
    productName: document.querySelector('.header-product-name')?.textContent || '',
    tagline: document.querySelector('.header-tagline')?.textContent || '',
    navWidth: document.getElementById('sherlock-nav')?.offsetWidth,
    modalHidden: document.getElementById('welcome-modal')?.classList.contains('hidden'),
    bodyClass: document.body.className
  });
  console.log(JSON.stringify(state));
  
  await page.screenshot({ path: 'C:\\Users\\thero\\AppData\\Local\\Temp\\sherlock-final.png', fullPage: true });
  console.log('Screenshot saved');
  await browser.close();
}

main().catch(e => { console.error(e); process.exit(1); });