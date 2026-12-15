import { chromium } from 'playwright-core';
const OUT = 'C:/Users/bruno.antunes/Documents/Projetos/SmartMarket/evidence/s1/';
const URL = 'http://127.0.0.1:5173/';
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const r = { notFound: [], errors: [], writes: [] };
const watch = (page, tag) => {
  page.on('response', (res) => res.status() >= 400 && r.notFound.push({ tag, status: res.status(), url: res.url() }));
  page.on('pageerror', (e) => r.errors.push({ tag, e: String(e) }));
  page.on('console', (m) => m.type() === 'error' && r.errors.push({ tag, console: m.text() }));
  page.on('request', (q) => (q.method() !== 'GET' || q.url().includes('/v1')) && r.writes.push(q.url()));
};
const nb = (s) => s.replace(/\u00a0/g, ' ');
// Desktop: pausa antes do fim
let ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
let page = await ctx.newPage(); watch(page, 'desktop');
await page.goto(URL); await page.waitForSelector('.scene-canvas canvas', { timeout: 30000 }); await page.waitForTimeout(1500);
await page.screenshot({ path: OUT + 'desktop-01-inicial.png' });
await page.getByRole('button', { name: /^▶ Reproduzir$|Reproduzir$/ }).first().click();
await page.waitForTimeout(2500);
await page.getByRole('button', { name: /Pausar/ }).click();
const p1 = await page.locator('#timeline').inputValue(); await page.waitForTimeout(1500);
const p2 = await page.locator('#timeline').inputValue();
r.pause = { p1, p2, congelou: p1 === p2 && p1 !== '0' && p1 !== '27500' };
// teclado antes do 1º evento
await page.getByRole('button', { name: /Reiniciar/ }).click();
await page.mouse.click(1200, 880);
await page.keyboard.press('ArrowRight');
r.teclado = { total: nb(await page.getByTestId('cart-total').textContent()) };
await page.keyboard.press('Space'); await page.waitForTimeout(800);
r.espaco = { botao: await page.getByRole('button', { name: /Pausar|Reproduzir/ }).first().textContent() };
await page.keyboard.press('Space');
for (const [t, nome] of [[5000, 'evento-2'], [17500, 'evento-4']]) {
  await page.locator('#timeline').fill(String(t)); await page.waitForTimeout(800);
  await page.screenshot({ path: OUT + `desktop-${nome}.png` });
}
// seleção por clique na cena: clicar no centro projetado da gôndola B não é trivial; usar o avatar via botão + foco
await page.getByRole('button', { name: 'Cliente V01' }).click();
await page.getByRole('button', { name: 'Focar seleção' }).click(); await page.waitForTimeout(900);
await page.screenshot({ path: OUT + 'desktop-foco-V01.png' });
await ctx.close();
// Mobile
ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
page = await ctx.newPage(); watch(page, 'mobile');
await page.goto(URL); await page.waitForSelector('.scene-canvas canvas', { timeout: 30000 }); await page.waitForTimeout(1500);
await page.locator('.scene-box').screenshot({ path: OUT + 'mobile-cena.png' });
r.mobile = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: innerWidth }));
await page.screenshot({ path: OUT + 'mobile-full.png', fullPage: true });
await ctx.close();
await browser.close();
console.log(JSON.stringify(r, null, 1));
