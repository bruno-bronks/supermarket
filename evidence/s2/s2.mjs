// Verificação S2 no navegador. Requer playwright-core (fora do projeto), Vite em 5173 e a porta 8000 livre.
// Uso: node s2.mjs <raiz do projeto> <banco descartável>
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
const [RAIZ, BANCO] = process.argv.slice(2);
const OUT = `${RAIZ}/evidence/s2/`;
const URL_APP = 'http://127.0.0.1:5173/';
const r = { erros: [], http4xx5xx: [] };
const nb = (s) => s.replace(/\u00a0/g, ' ');

let api;
const ligar = async () => {
  api = spawn(`${RAIZ}/.venv/Scripts/python.exe`, ['-m', 'uvicorn', 'app:app', '--app-dir', RAIZ, '--host', '127.0.0.1', '--port', '8000'], { env: { ...process.env, RETAIL_DB: BANCO }, stdio: ['ignore', 'ignore', 'pipe'] });
  let log = '';
  api.stderr.on('data', (d) => (log += d));
  const inicio = Date.now();
  while (Date.now() - inicio < 90000) {
    if (await fetch('http://127.0.0.1:8000/openapi.json').then((x) => x.ok, () => false)) return (r.subidaApiMs ??= []).push(Date.now() - inicio);
    await new Promise((f) => setTimeout(f, 250));
  }
  throw new Error('API não subiu: ' + log);
};
const desligar = () => new Promise((f) => { api.once('exit', f); api.kill(); });

const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  await ligar();
  const abrir = async (viewport, extra = {}) => {
    const ctx = await browser.newContext({ viewport, ...extra });
    const page = await ctx.newPage();
    const posts = [];
    page.on('pageerror', (e) => r.erros.push(String(e)));
    page.on('console', (m) => m.type() === 'error' && r.erros.push(m.text()));
    page.on('response', (x) => x.status() >= 400 && r.http4xx5xx.push(`${x.status()} ${new URL(x.url()).pathname}`));
    page.on('request', (q) => q.method() !== 'GET' && posts.push(q.postData()));
    return { page, posts, ctx };
  };
  const botao = (page, name) => page.getByRole('button', { name, exact: true });
  const sit = (page, re, timeout = 60000) => page.getByTestId('situacao').filter({ hasText: re }).waitFor({ timeout });
  const ler = async (page) => ({ situacao: await page.getByTestId('situacao').innerText(), total: nb(await page.getByTestId('cart-total').innerText()), mensagem: await page.getByTestId('mensagem').innerText() });

  // 1. Desktop, com animação: divergência, revisão e encerramento
  const a = await abrir({ width: 1440, height: 900 });
  await a.page.goto(URL_APP);
  await a.page.waitForSelector('.scene-canvas canvas');
  await botao(a.page, 'Próximo evento').or(a.page.getByRole('button', { name: /próximo evento/i })).first().click();
  r.replay = { total: nb(await a.page.getByTestId('cart-total').innerText()), posts: a.posts.length };
  await botao(a.page, 'Simulador conectado').click();
  await a.page.waitForSelector('.scene-canvas canvas');
  await botao(a.page, 'Nova execução').click();
  r.postsAoIniciar = a.posts.length;
  await a.page.getByLabel('Velocidade').selectOption('4');
  await botao(a.page, 'Automático').click();
  await sit(a.page, /revisão/);
  r.pendencia = await ler(a.page);
  await botao(a.page, 'Consultar evidência').click();
  await botao(a.page, 'Confirmar devolução').waitFor();
  await a.page.waitForTimeout(800);
  await a.page.screenshot({ path: OUT + 'desktop-revisao.png', fullPage: true });
  // alternar de modo preserva a execução
  await botao(a.page, 'Replay V01').click();
  await botao(a.page, 'Simulador conectado').click();
  await botao(a.page, 'Confirmar devolução').click();
  await sit(a.page, /Pronta/);
  r.aposRevisao = await ler(a.page);

  // 2. Falha real: API desligada antes do arroz, religada, mesmo corpo reenviado
  await desligar();
  const n = a.posts.length;
  await botao(a.page, 'Próximo comando').click();
  await sit(a.page, /Fora de sincronia/);
  r.apiForaDoAr = { ...(await ler(a.page)), posts: a.posts.length - n, corposIguais: new Set(a.posts.slice(n)).size === 1 };
  await a.page.screenshot({ path: OUT + 'desktop-fora-de-sincronia.png' });
  await ligar();
  await botao(a.page, 'Reenviar o mesmo comando').click();
  await sit(a.page, /Pronta/);
  r.recuperado = { ...(await ler(a.page)), mesmoCorpo: new Set(a.posts.slice(n)).size === 1 };

  // 3. Retorno perdido na saída: gravou uma vez, resposta duplicada
  await a.page.getByLabel('Falha simulada no próximo envio').selectOption('1');
  await botao(a.page, 'Próximo comando').click();
  await sit(a.page, /Encerrada/);
  r.final = await ler(a.page);
  r.linhas = (await a.page.locator('.events-area tbody tr').allInnerTexts()).map(nb);
  await a.page.getByText(/Leitura das/).waitFor();
  r.funil = (await a.page.locator('.table-area tbody tr').allInnerTexts()).map(nb);
  await a.page.screenshot({ path: OUT + 'desktop-encerrada.png', fullPage: true });
  r.ids = a.posts.map((p) => JSON.parse(p).id);
  await a.ctx.close();

  // 4. Celular, só teclado, sem WebGL
  const m = await abrir({ width: 390, height: 844 }, { deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await m.page.goto(URL_APP + '?modo=conectado');
  await m.page.waitForSelector('.scene-canvas canvas');
  await m.page.getByLabel('Cenário').selectOption('confianca');
  await m.page.getByLabel('Reduzir movimento').check();
  await botao(m.page, 'Nova execução').click();
  await botao(m.page, 'Automático').focus();
  await m.page.keyboard.press('Enter');
  await sit(m.page, /revisão/);
  await botao(m.page, 'Consultar evidência').focus();
  await m.page.keyboard.press('Enter');
  await botao(m.page, 'Confirmar retirada').waitFor();
  r.mobile = await m.page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth }));
  await m.page.screenshot({ path: OUT + 'mobile-revisao.png', fullPage: true });
  await botao(m.page, 'Confirmar retirada').focus();
  await m.page.keyboard.press('Enter');
  await sit(m.page, /Pronta/);
  await botao(m.page, 'Próximo comando').click();
  await sit(m.page, /Encerrada/);
  r.mobileFinal = await ler(m.page);
  await m.page.goto(URL_APP + '?modo=conectado&webgl=0');
  r.semWebgl = await m.page.getByText(/Cena 3D indisponível/).innerText();
} finally {
  await browser.close();
  api?.kill();
  writeFileSync(OUT + 'browser-report.json', JSON.stringify(r, null, 1) + '\n');
  console.log(JSON.stringify(r, null, 1));
}
