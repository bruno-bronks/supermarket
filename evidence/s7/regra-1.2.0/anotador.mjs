// Tela do anotador com o campo "Outra pessoa ao alcance" (D68), servida por `python -m simulator.bancada anotar` em pasta temporária.
// Requer playwright-core fora do projeto: copie este arquivo para uma pasta com ele instalado. Uso: node anotador.mjs <raiz do projeto> <pasta da evidência>
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright-core';
const [RAIZ, OUT] = process.argv.slice(2);
const APP = 'http://127.0.0.1:8013';
const PY = process.platform === 'win32' ? `${RAIZ}/.venv/Scripts/python.exe` : `${RAIZ}/.venv/bin/python`;
const pasta = mkdtempSync(join(tmpdir(), 'retail-janela-'));
const tela = spawn(PY, ['-m', 'simulator.bancada', 'anotar', pasta, '--anotador', '1', '--porta', '8013'], { cwd: RAIZ, env: { ...process.env, PYTHONUTF8: '1' }, stdio: 'ignore' });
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
  await p.keyboard.press('Space');
  const f = p.locator('form').first();
  await f.getByLabel('Zona').selectOption('A');
  await f.getByLabel('Cartão').fill('c05');
  await f.getByLabel('Ação').selectOption('pegar');
  await f.getByLabel('Produto').selectOption('cafe');
  // Sem responder sobre outra pessoa, não grava.
  await f.getByRole('button', { name: 'Gravar' }).click();
  r.semRespostaNaoGrava = (await p.locator('form').count()) === 1;
  await f.getByLabel('Outra pessoa ao alcance').focus();
  await p.keyboard.type('S');
  r.escolhidoPeloTeclado = await f.getByLabel('Outra pessoa ao alcance').inputValue();
  await f.getByRole('button', { name: 'Gravar' }).click();
  await p.getByText('C05 pegou 1 café · outra pessoa').waitFor();
  await p.keyboard.press('Space');
  const g = p.locator('form').first();
  await g.getByLabel('Zona').selectOption('B');
  await g.getByLabel('Cartão').fill('C06');
  await g.getByLabel('Ação').selectOption('pegar');
  await g.getByLabel('Produto').selectOption('arroz');
  await g.getByLabel('Outra pessoa ao alcance').selectOption('nao');
  await g.getByRole('button', { name: 'Gravar' }).click();
  await p.getByText('C06 pegou 1 arroz').waitFor();
  r.rolagemHorizontal = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  r.alvoMinimoPx = Math.min(...(await p.locator('button, select').evaluateAll((bs) => bs.map((b) => b.getBoundingClientRect().height))));
  await p.keyboard.press('Space');
  await p.screenshot({ path: `${OUT}/celular-anotador.png`, fullPage: true });
  r.arquivo = readFileSync(join(pasta, 'anotador-1.jsonl'), 'utf8').trim().split('\n').map((x) => { const { cartao, outra_pessoa } = JSON.parse(x); return { cartao, outra_pessoa }; });
} finally {
  await Promise.race([browser?.close(), new Promise((f) => setTimeout(f, 5000))]);
  tela.kill();
  rmSync(pasta, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
}
writeFileSync(`${OUT}/browser-report.json`, JSON.stringify(r, null, 1) + '\n');
console.log(JSON.stringify(r, null, 1));
process.exit(0);
