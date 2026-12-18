// Verificação S7B no navegador: a tela de anotação, servida por `python -m simulator.bancada anotar` em pasta temporária.
// Requer playwright-core fora do projeto. Uso: node s7b.mjs <raiz do projeto>
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright-core';
const [RAIZ] = process.argv.slice(2);
const OUT = import.meta.dirname;
const APP = 'http://127.0.0.1:8011';
const PY = process.platform === 'win32' ? `${RAIZ}/.venv/Scripts/python.exe` : `${RAIZ}/.venv/bin/python`;
const pasta = mkdtempSync(join(tmpdir(), 'retail-s7b-'));
const tela = spawn(PY, ['-m', 'simulator.bancada', 'anotar', pasta, '--anotador', '1', '--porta', '8011'], { cwd: RAIZ, env: { ...process.env, PYTHONUTF8: '1' }, stdio: 'ignore' });
const r = { erros: [], externos: [] };
let browser;
try {
  for (let i = 0; !(await fetch(APP).then((x) => x.ok, () => false)); i++) {
    if (i > 80) throw new Error('a tela não respondeu');
    await new Promise((f) => setTimeout(f, 250));
  }
  browser = await chromium.launch({ channel: 'chrome', headless: true });
  const p = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  p.on('pageerror', (e) => r.erros.push(String(e)));
  p.on('console', (m) => { if (m.type() === 'error') r.erros.push(m.text()); });
  p.on('request', (q) => { if (!q.url().startsWith(APP)) r.externos.push(q.url()); });
  await p.goto(APP);

  // Dois toques seguidos guardam os dois instantes; os detalhes são preenchidos depois.
  await p.keyboard.press('m');
  await p.getByText('gravado', { exact: false }).waitFor();
  await p.keyboard.press('Space');
  await p.waitForTimeout(700);
  await p.keyboard.press('Space');
  r.abertos = await p.locator('form').count();
  await p.reload();
  r.abertosDepoisDeRecarregar = await p.locator('form').count();

  // Só pelo teclado.
  const f = p.locator('form').first();
  await f.getByRole('button', { name: 'Gravar' }).click();
  r.vazioNaoGrava = (await p.locator('form').count()) === 2;
  await f.getByLabel('Zona').focus();
  await p.keyboard.type('A');
  await p.keyboard.press('Tab');
  await p.keyboard.type('c 3');
  r.cartaoInvalido = await f.getByLabel('Cartão').evaluate((e) => !e.checkValidity());
  await f.getByLabel('Cartão').fill('c03');
  await f.getByLabel('Ação').selectOption('pegar');
  await f.getByLabel('Produto').selectOption('cafe');
  await f.getByLabel('Unidades').fill('2');
  await p.keyboard.press('Enter');
  await p.getByText('C03 pegou 2 café').waitFor();
  await p.locator('form').getByRole('button', { name: 'Descartar' }).click();
  r.abertosNoFim = await p.locator('form').count();
  await p.screenshot({ path: `${OUT}/celular-anotador.png`, fullPage: true });
  await p.getByRole('button', { name: /^Anular .*C03/ }).click();
  await p.locator('.anulado').waitFor();
  r.rolagemHorizontal = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  r.alvoMinimoPx = Math.min(...(await p.locator('button').evaluateAll((bs) => bs.map((b) => b.getBoundingClientRect().height))));

  // Servidor fora do ar: avisa e não perde o instante.
  await p.getByRole('button', { name: /Alguém pegou/ }).click();
  const fim = new Promise((x) => tela.once('exit', x));
  tela.kill();
  await fim;
  const g = p.locator('form');
  await g.getByLabel('Zona').selectOption('B');
  await g.getByLabel('Cartão').fill('C04');
  await g.getByLabel('Ação').selectOption('devolver');
  await g.getByLabel('Produto').selectOption('arroz');
  r.errosAntesDaQueda = r.erros.length;
  await g.getByRole('button', { name: 'Gravar' }).click();
  await p.getByText('Não foi gravado. Tente de novo.').waitFor();
  r.formularioMantido = (await g.count()) === 1;
  r.erros = r.erros.slice(0, r.errosAntesDaQueda); // a falha de rede acima é provocada
  r.arquivo = readFileSync(join(pasta, 'anotador-1.jsonl'), 'utf8').trim().split('\n').map((x) => { const { tipo, zona, cartao, unidades } = JSON.parse(x); return { tipo, zona, cartao, unidades }; });
} finally {
  // Com o servidor já encerrado, o Chrome às vezes não conclui o fechamento; process.exit o encerra.
  await Promise.race([browser?.close(), new Promise((f) => setTimeout(f, 5000))]);
  tela.kill();
  rmSync(pasta, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
}
writeFileSync(`${OUT}/browser-report-s7b.json`, JSON.stringify(r, null, 1) + '\n');
console.log(JSON.stringify(r, null, 1));
process.exit(0);
