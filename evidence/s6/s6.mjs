// Verificação S6 no navegador: API já no ar em 8001 com banco descartável e build servido por vite preview (5174).
// Rode npm run build antes. Requer playwright-core fora do projeto. Uso: node s6.mjs <raiz do projeto>
import { execFileSync, spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
const [RAIZ] = process.argv.slice(2);
const OUT = `${RAIZ}/evidence/s6/`;
const API = 'http://127.0.0.1:8001';
const APP = 'http://127.0.0.1:5174/';
const env = { ...process.env, RETAIL_API_PORT: '8001', PYTHONUTF8: '1' };
const r = { erros: [], respostas: [], externos: [], escritas: [] };
const ler = async (rota) => (await fetch(API + rota, { headers: { 'X-Demo-Key': 'rio-gestor' } })).json();
const marca = Date.now().toString(36);
for (const [id, ...args] of [[`a-${marca}`, '--clientes', '25', '--arroz', '8', '--devolucao', '0.4'], [`b-${marca}`, '--clientes', '15', '--devolucao', '0.1']])
  execFileSync(`${RAIZ}/.venv/Scripts/python.exe`, ['-m', 'simulator', '--porta', '8001', '--id', id, '--velocidade', '0', '--semente', '5', '--cafe', '20', '--itens', '1', ...args], { cwd: RAIZ, env, timeout: 120000 });
const runs = await ler('/v1/runs');
const run = runs.find((x) => x.id === `a-${marca}`).run_id;
const vite = spawn(process.execPath, [`${RAIZ}/web/node_modules/vite/bin/vite.js`, 'preview', '--host', '127.0.0.1', '--port', '5174', '--strictPort'], { cwd: `${RAIZ}/web`, env, stdio: 'ignore' });
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
try {
  for (let i = 0; i < 100 && !(await fetch(APP).then((x) => x.ok, () => false)); i++) await new Promise((f) => setTimeout(f, 250));
  const nova = async (viewport) => {
    const page = await (await browser.newContext({ viewport })).newPage();
    page.on('pageerror', (e) => r.erros.push(String(e)));
    page.on('console', (m) => m.type() === 'error' && r.erros.push(m.text()));
    page.on('request', (q) => {
      if (!/^(http:\/\/127\.0\.0\.1:5174|data:|blob:)/.test(q.url())) r.externos.push(q.url());
      if (q.method() !== 'GET') r.escritas.push(new URL(q.url()).pathname);
    });
    await page.goto(`${APP}?modo=operacoes&execucao=${run}&area=assistente`);
    return page;
  };
  const p = await nova({ width: 1440, height: 900 });
  await p.getByLabel('Comparar com').selectOption({ label: `b-${marca}` });
  const cartoes = p.locator('.as-lista > li');
  for (const q of ['Qual a conversão do café?', 'Por que o café foi devolvido?', 'O que preciso repor primeiro?', 'Qual a conversão do leite?', 'Compare as duas execuções', 'Aumente o preço em 10%.', 'Compare com uma loja sem vínculo.', 'Quantas vendas de feijão?']) {
    const n = await cartoes.count();
    await p.getByRole('textbox', { name: 'Pergunta' }).fill(q);
    await p.keyboard.press('Enter');
    await cartoes.nth(n).waitFor();
    r.respostas.push({ pergunta: q, situacao: await cartoes.first().locator('.badge').innerText(), texto: await cartoes.first().locator('.as-texto').innerText() });
  }
  await p.locator('details').first().click();
  await p.screenshot({ path: `${OUT}desktop-assistente.png`, fullPage: true });
  // O número da tela é o do Analytics.
  const a = await ler(`/v1/runs/${run}/analytics`);
  const c = a.funil.find((f) => f.sku === 'cafe').conversao;
  r.conversaoConfere = r.respostas[0].texto.includes(`Conversão: ${(100 * c.valor).toFixed(1).replace('.', ',')}%, ${c.numerador} de ${c.denominador}.`);

  const m = await nova({ width: 390, height: 844 });
  await m.getByRole('button', { name: 'O que preciso repor primeiro?' }).focus();
  await m.keyboard.press('Enter');
  await m.locator('.as-lista > li').first().waitFor();
  await m.locator('summary').first().focus();
  await m.keyboard.press('Enter');
  r.celular = await m.evaluate(() => ({ rolagemHorizontal: document.documentElement.scrollWidth > innerWidth, origemAberta: !!document.querySelector('details[open]') }));
  await m.screenshot({ path: `${OUT}celular-assistente.png`, fullPage: true });

  // Caso 6: API fora do ar, provocado no navegador.
  const antes = r.erros.length;
  await p.route('**/v1/assistant', (x) => x.abort());
  await p.getByRole('textbox', { name: 'Pergunta' }).fill('Qual a conversão do arroz?');
  await p.keyboard.press('Enter');
  await p.getByRole('alert').first().waitFor();
  r.foraDoAr = await p.getByRole('alert').first().innerText();
  r.errosEsperadosDaQueda = r.erros.splice(antes).length;

  const log = await ler('/v1/assistant/log');
  r.auditoria = { linhas: log.length, situacoes: log.map((x) => x.situacao), semTexto: !JSON.stringify(log).includes('feijão'), gasto: log.reduce((s, x) => s + x.gasto_centavos, 0), duracaoMaximaMs: Math.max(...log.map((x) => x.duracao_ms)) };
} finally {
  await browser.close();
  vite.kill();
}
r.escritas = [...new Set(r.escritas)];
writeFileSync(`${OUT}browser-report.json`, JSON.stringify(r, null, 1) + '\n');
console.log(JSON.stringify(r, null, 1));
