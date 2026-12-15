// Verificação S4 no navegador: API já no ar em 8001 com banco descartável, build servido por vite preview (5174) e motor real.
// Rode npm run build antes. Requer playwright-core fora do projeto. Uso: node s4.mjs <raiz do projeto>
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
const [RAIZ] = process.argv.slice(2);
const OUT = `${RAIZ}/evidence/s4/`;
const PY = `${RAIZ}/.venv/Scripts/python.exe`;
const API = 'http://127.0.0.1:8001';
const APP = 'http://127.0.0.1:5174/';
const r = { erros: [], escritas: {} };
const env = { ...process.env, RETAIL_API_PORT: '8001', PYTHONUTF8: '1' };
const pausa = (ms) => new Promise((f) => setTimeout(f, ms));
const ler = async (rota, perfil) => {
  const x = await fetch(API + rota, { headers: { 'X-Demo-Key': `rio-${perfil}` } });
  return { status: x.status, json: await x.json() };
};
const motores = [];
const motor = (...args) => {
  const p = spawn(PY, ['-m', 'simulator', '--porta', '8001', ...args], { cwd: RAIZ, env });
  motores.push(p);
  let saida = '';
  p.stdout.on('data', (d) => (saida += d));
  p.stderr.on('data', (d) => (saida += d));
  return new Promise((f) => p.once('exit', (codigo) => f({ codigo, saida: saida.trim() })));
};
const vite = spawn(process.execPath, [`${RAIZ}/web/node_modules/vite/bin/vite.js`, 'preview', '--host', '127.0.0.1', '--port', '5174', '--strictPort'], { cwd: `${RAIZ}/web`, env, stdio: 'ignore' });
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  for (let i = 0; i < 100 && !(await fetch(APP).then((x) => x.ok, () => false)); i++) await pausa(250);
  const nova = async (viewport, extra = {}) => {
    const ctx = await browser.newContext({ viewport, acceptDownloads: true, ...extra });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => r.erros.push(String(e)));
    page.on('console', (m) => m.type() === 'error' && r.erros.push(m.text()));
    page.on('request', (q) => {
      if (q.method() === 'GET') return;
      const c = JSON.parse(q.postData());
      const k = `${q.headers()['x-demo-key']} ${c.evento?.kind ?? c.tipo}`;
      r.escritas[k] = (r.escritas[k] ?? 0) + 1;
    });
    return page;
  };
  const id = `fila-${Date.now().toString(36)}`;
  const fimA = motor('--id', id, '--clientes', '12', '--divergencia', '0.3', '--arroz', '4', '--pausa', 'visita', '--velocidade', '8', '--intervalo', '2500');
  let run;
  for (let i = 0; i < 80 && !run; i++) { await pausa(250); run = (await ler('/v1/runs', 'gestor')).json.find((x) => x.id === id)?.run_id; }
  const url = (area) => `${APP}?modo=operacoes&execucao=${run}&area=${area}`;

  const cena = await nova({ width: 1440, height: 900 });
  await cena.goto(`${APP}?modo=clientes&execucao=${run}`);
  const f = await nova({ width: 1440, height: 900 });
  await f.goto(url('fila'));
  await f.locator('[data-testid^=pendencia-]').nth(2).waitFor({ timeout: 90000 });
  r.filaMaxima = await f.locator('[data-testid^=pendencia-]').count();
  await f.screenshot({ path: `${OUT}desktop-fila.png`, fullPage: true });
  // Espera uma retirada sem saldo, que só pode ser confirmada depois da contagem.
  await f.locator('[data-testid^=pendencia-]').filter({ has: f.getByRole('heading', { name: 'prateleira sem saldo' }) }).first().waitFor({ timeout: 90000 });
  const semSaldo = f.locator('[data-testid^=pendencia-]').filter({ has: f.getByRole('heading', { name: 'prateleira sem saldo' }) }).first();
  await semSaldo.getByLabel('Justificativa').selectOption('contagem_fisica');
  r.bloqueadaAntesDeContar = await semSaldo.getByRole('button', { name: 'Confirmar retirada' }).isDisabled();

  const p = await nova({ width: 1440, height: 900 });
  await p.goto(url('prateleiras'));
  const b = p.getByTestId('zona-B');
  await b.getByRole('button', { name: 'Reservar tarefa' }).click();
  await b.getByLabel('Contado antes de repor').fill('2');
  await b.getByLabel('Unidades repostas').fill('10');
  await p.screenshot({ path: `${OUT}desktop-prateleiras.png`, fullPage: true });
  const antes = (await ler(`/v1/runs/${run}/shelf`, 'repositor')).json.zonas[1];
  await b.getByRole('button', { name: 'Confirmar contagem e reposição' }).click();
  await p.getByText('contagem e reposição gravadas').waitFor();
  const depois = (await ler(`/v1/runs/${run}/shelf`, 'repositor')).json.zonas[1];
  r.contagem = { antes: antes.saldo, reservada: !!antes.tarefa, depois: depois.saldo, repostos: depois.repostos, ajustes: depois.ajustes };
  await semSaldo.getByText('contada depois da leitura').waitFor();
  await semSaldo.getByRole('button', { name: 'Confirmar retirada' }).click();
  await f.getByText('Decisão gravada para').waitFor();

  // Papel da pessoa: esvazia a fila até o motor terminar.
  let acabou = null;
  void fimA.then((x) => (acabou = x));
  while (!acabou) {
    const c = f.locator('[data-testid^=pendencia-]').first();
    try {
      await c.getByLabel('Justificativa').selectOption('leitura_invalida', { timeout: 1000 });
      await c.getByRole('button', { name: 'Ignorar leitura' }).click({ timeout: 1000 });
    } catch { /* fila vazia ou cartão já resolvido */ }
    await pausa(200);
  }
  r.motorA = acabou;
  await cena.getByTestId('conexao').filter({ hasText: 'Encerrada' }).waitFor({ timeout: 30000 });
  r.cena = await cena.getByTestId('mensagem').textContent();
  await cena.getByRole('button', { name: 'Ir para o mais recente' }).click();
  await cena.screenshot({ path: `${OUT}desktop-cena.png` });
  const s = (await ler(`/v1/runs/${run}`, 'revisor')).json;
  const sh = (await ler(`/v1/runs/${run}/shelf`, 'repositor')).json;
  r.totais = sh.zonas.filter((z) => z.sku).map((z) => {
    const carrinhos = Object.values(s.sessoes).reduce((n, v) => n + (v.cart[z.sku] ?? 0), 0);
    return { sku: z.sku, inicial: s.estoque_inicial[z.sku], repostos: z.repostos, ajustes: z.ajustes, prateleira: z.saldo, carrinhos, fecha: s.estoque_inicial[z.sku] + z.repostos + z.ajustes === z.saldo + carrinhos };
  });

  r.motorB = await motor('--id', `${id}-b`, '--semente', '7', '--clientes', '25', '--intervalo', '3000', '--velocidade', '0', '--itens', '1');
  const outra = (await ler('/v1/runs', 'gestor')).json.find((x) => x.id === `${id}-b`).run_id;
  const a = await nova({ width: 1440, height: 900 });
  await a.goto(url('analytics'));
  await a.locator('.heat').first().waitFor();
  await a.getByLabel('Comparar com').selectOption(outra);
  await a.locator('.heat').nth(1).waitFor();
  await a.locator('.heat svg rect').nth(40).hover();
  r.dicaDoMapa = await a.locator('.heat-leitura').first().textContent();
  r.comparacao = await a.getByText('Execuções lado a lado').textContent();
  await a.screenshot({ path: `${OUT}desktop-analytics.png`, fullPage: true });
  const [d] = await Promise.all([a.waitForEvent('download'), a.getByRole('button', { name: 'Exportar CSV' }).click()]);
  const csv = readFileSync(await d.path(), 'utf8').trimEnd().split('\r\n');
  r.csv = { nome: d.suggestedFilename(), linhas: csv.length, coortes: [...new Set(csv.slice(1).map((l) => l.split(';')[1]))] };
  await a.getByLabel('Até (s)').fill('20');
  await a.getByText('0 a 20').or(a.locator('.heat')).first().waitFor();

  // Celular, teclado e sem WebGL.
  r.celular = {};
  const m = await nova({ width: 390, height: 844 }, { isMobile: true, hasTouch: true });
  for (const area of ['fila', 'prateleiras', 'analytics']) {
    await m.goto(`${url(area)}&webgl=0`);
    await (area === 'analytics' ? m.locator('.heat').first() : m.getByText('Última leitura da API')).waitFor();
    r.celular[area] = await m.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    await m.screenshot({ path: `${OUT}celular-${area}.png`, fullPage: true });
  }
  const k = await nova({ width: 1000, height: 800 });
  await k.goto(url('fila'));
  await k.getByRole('button', { name: 'Prateleiras' }).focus();
  await k.keyboard.press('Enter');
  await k.getByTestId('zona-B').waitFor();
  r.teclado = new URL(k.url()).searchParams.get('area');
} catch (e) {
  r.falha = String(e.stack);
} finally {
  await browser.close();
  vite.kill();
  motores.forEach((x) => x.kill());
  writeFileSync(`${OUT}browser-report.json`, JSON.stringify(r, null, 1) + '\n');
  console.log(JSON.stringify(r, null, 1));
}
