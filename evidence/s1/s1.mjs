import { chromium } from 'playwright-core';
import fs from 'node:fs';
import path from 'node:path';

const OUT = 'C:/Users/bruno.antunes/Documents/Projetos/SmartMarket/evidence/s1';
const BASE = 'http://127.0.0.1:5173/';
fs.mkdirSync(OUT, { recursive: true });

const report = {
  consoleMessages: [],
  consoleErrorsWarnings: [],
  pageErrors: [],
  requests: [],
  suspiciousRequests: [],
  scenarios: {},
  stepErrors: [],
};

const norm = (s) => (s ?? '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const shot = (page, name, fullPage = false) =>
  page.screenshot({ path: path.join(OUT, name), fullPage });

function attach(page, tag) {
  page.setDefaultTimeout(15000);
  page.on('console', (m) => {
    const rec = { tag, type: m.type(), text: m.text() };
    report.consoleMessages.push(rec);
    if (m.type() === 'error' || m.type() === 'warning') report.consoleErrorsWarnings.push(rec);
  });
  page.on('pageerror', (e) => report.pageErrors.push({ tag, message: String((e && e.message) || e) }));
  page.on('request', (r) => {
    const rec = { tag, method: r.method(), url: r.url() };
    report.requests.push(rec);
    if (r.method() !== 'GET' || r.url().includes('/v1')) report.suspiciousRequests.push(rec);
  });
}

async function step(name, fn) {
  try {
    return await fn();
  } catch (e) {
    report.stepErrors.push({ step: name, error: String((e && e.message) || e).split('\n')[0] });
    return undefined;
  }
}

const snap = async (page) => ({
  total: norm(await page.locator('[data-testid=cart-total]').first().textContent()),
  status: norm(await page.locator('[data-testid=cart-status]').first().textContent()),
  slider: await page.locator('#timeline').first().evaluate((el) => el.value),
});

const browser = await chromium.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});

try {
  // ---------- Cenario 1: desktop ----------
  const dctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await dctx.newPage();
  attach(page, 'desktop');
  const d = (report.scenarios.desktop = { events: [], selections: {}, playback: {}, keyboard: {} });

  await step('d-open', async () => {
    await page.goto(BASE, { waitUntil: 'load' });
    await page.waitForSelector('.scene-canvas canvas', { timeout: 20000 });
  });
  await step('d-a-canvas', async () => {
    await page.waitForTimeout(1500);
    d.canvas = {
      exists: (await page.locator('.scene-canvas canvas').count()) > 0,
      box: await page.locator('.scene-canvas canvas').first().boundingBox(),
      attrs: await page.locator('.scene-canvas canvas').first().evaluate((c) => ({ width: c.width, height: c.height })),
    };
    await shot(page, 'desktop-01-inicial.png');
  });

  await step('d-b-events', async () => {
    d.events.push({ n: 1, ...(await snap(page)) });
    for (let i = 2; i <= 5; i++) {
      await page.getByRole('button', { name: 'Próximo evento' }).click();
      await page.waitForTimeout(600);
      d.events.push({ n: i, ...(await snap(page)) });
      await shot(page, `desktop-evento-${i}.png`);
    }
  });

  for (const [label, file, key] of [
    ['A • Café', 'desktop-sel-A.png', 'A'],
    ['B • Arroz', 'desktop-sel-B.png', 'B'],
    ['M • Mista', 'desktop-sel-M.png', 'M'],
    ['Cliente V01', 'desktop-sel-V01.png', 'V01'],
  ]) {
    await step(`d-c-${key}`, async () => {
      await page.getByRole('button', { name: label }).click();
      await page.waitForTimeout(500);
      d.selections[key] = norm(await page.locator('section[aria-labelledby=inspector-title]').first().textContent());
      await shot(page, file);
    });
  }

  await step('d-d-vista', async () => {
    await page.getByRole('button', { name: 'Vista superior' }).click();
    await page.waitForTimeout(800);
    await shot(page, 'desktop-vista-superior.png');
    await page.getByRole('button', { name: 'Visão geral' }).click();
    await page.waitForTimeout(500);
  });

  await step('d-e-playback', async () => {
    await page.getByRole('button', { name: 'Reiniciar' }).click();
    await page.waitForTimeout(500);
    d.playback.afterReset = await snap(page);

    try {
      await page.locator('label', { hasText: '4×' }).first().click({ timeout: 8000 });
    } catch (e) {
      report.stepErrors.push({ step: 'd-e-label-4x-normal-click', error: String(e.message).split('\n')[0] });
      await page.locator('label', { hasText: '4×' }).first().click({ force: true, timeout: 8000 });
    }
    report.scenarios.desktop.playback.speedLabelCount = await page.locator('label', { hasText: '4×' }).count();
    report.scenarios.desktop.playback.speed4xChecked = await page.locator('input[name=speed][value="4"]').first().isChecked().catch(() => 'n/a');
    await page.waitForTimeout(200);

    const t0 = Date.now();
    await page.getByRole('button', { name: /Reproduzir|Pausar/ }).click();
    d.playback.fps = await page.evaluate(
      () =>
        new Promise((resolve) => {
          let n = 0;
          const start = performance.now();
          const f = (now) => {
            n++;
            if (now - start < 3000) requestAnimationFrame(f);
            else resolve({ frames: n, fps: +(n / ((now - start) / 1000)).toFixed(2), ms: Math.round(now - start) });
          };
          requestAnimationFrame(f);
        })
    );
    const elapsed = Date.now() - t0;
    if (elapsed < 8000) await page.waitForTimeout(8000 - elapsed);
    await shot(page, 'desktop-reproduzindo.png');
    d.playback.sliderWhilePlaying = await page.locator('#timeline').first().evaluate((el) => el.value);
    d.playback.totalWhilePlaying = norm(await page.locator('[data-testid=cart-total]').first().textContent());

    await page.getByRole('button', { name: /Reproduzir|Pausar/ }).click();
    await page.waitForTimeout(300);
    d.playback.pausedA = await page.locator('#timeline').first().evaluate((el) => el.value);
    await page.waitForTimeout(1000);
    d.playback.pausedB = await page.locator('#timeline').first().evaluate((el) => el.value);
  });

  await step('d-f-keyboard', async () => {
    await page.mouse.click(5, 880);
    await page.keyboard.press('ArrowRight');
    await page.waitForTimeout(600);
    d.keyboard.afterArrowRight = await snap(page);
  });

  await dctx.close();

  // ---------- Cenario 2: mobile ----------
  const mctx = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  });
  const mp = await mctx.newPage();
  attach(mp, 'mobile');
  const m = (report.scenarios.mobile = { tabOrder: [] });

  await step('m-open', async () => {
    await mp.goto(BASE, { waitUntil: 'load' });
    await mp.waitForSelector('.scene-canvas canvas', { timeout: 20000 });
    await mp.waitForTimeout(1500);
  });
  await step('m-scroll', async () => {
    m.width = await mp.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      horizontalScroll: document.documentElement.scrollWidth > window.innerWidth,
    }));
    await shot(mp, 'mobile-01.png');
    await shot(mp, 'mobile-full.png', true);
  });
  await step('m-events', async () => {
    for (let i = 0; i < 2; i++) {
      await mp.getByRole('button', { name: 'Próximo evento' }).click();
      await mp.waitForTimeout(600);
    }
    await shot(mp, 'mobile-evento-3.png', true);
  });
  await step('m-order', async () => {
    m.order = await mp.evaluate(() =>
      ['.scene-area', '.controls-area', '.side-area', '.events-area', '.table-area'].map((s) => {
        const el = document.querySelector(s);
        return { selector: s, top: el ? el.getBoundingClientRect().top : null };
      })
    );
  });
  await step('m-tab', async () => {
    for (let i = 1; i <= 12; i++) {
      await mp.keyboard.press('Tab');
      const info = await mp.evaluate(() => {
        const a = document.activeElement;
        return {
          tag: a ? a.tagName : null,
          label: a ? (a.getAttribute('aria-label') || (a.textContent || '').trim().slice(0, 30)) : null,
        };
      });
      m.tabOrder.push({ i, ...info });
    }
  });
  await mctx.close();

  // ---------- Cenario 3: sem WebGL ----------
  const wctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const wp = await wctx.newPage();
  attach(wp, 'nowebgl');
  const w = (report.scenarios.noWebgl = {});
  await step('w-open', async () => {
    await wp.goto(BASE + '?webgl=0', { waitUntil: 'load' });
    await wp.waitForTimeout(3000);
    await shot(wp, 'nowebgl.png', true);
  });
  await step('w-check', async () => {
    const bodyText = norm(await wp.locator('body').innerText());
    w.indisponivelVisible = bodyText.includes('Cena 3D indisponível');
    w.tableRows = await wp.locator('table tr').count();
    w.canvasCount = await wp.locator('.scene-canvas canvas').count();
  });
  await wctx.close();
} finally {
  report.summary = {
    consoleErrorsWarningsCount: report.consoleErrorsWarnings.length,
    pageErrorsCount: report.pageErrors.length,
    suspiciousRequestsCount: report.suspiciousRequests.length,
    stepErrorsCount: report.stepErrors.length,
  };
  fs.writeFileSync(path.join(OUT, 'browser-report.json'), JSON.stringify(report, null, 2), 'utf8');
  await browser.close();
  console.log(JSON.stringify(report.summary));
}
