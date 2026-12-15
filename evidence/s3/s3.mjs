// Verificação S3 no navegador, com API (8001), build servido por vite preview (5174) e motor reais. Rode npm run build antes. Requer playwright-core fora do projeto.
// Uso: node s3.mjs <raiz do projeto> <banco descartável>
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
const [RAIZ, BANCO] = process.argv.slice(2);
const OUT = `${RAIZ}/evidence/s3/`;
const PY = `${RAIZ}/.venv/Scripts/python.exe`;
const APP = 'http://127.0.0.1:5174/?modo=clientes';
const r = { erros: [], escritas: [] };
const env = { ...process.env, RETAIL_DB: BANCO, RETAIL_API_PORT: '8001', PYTHONUTF8: '1' };
const esperarUrl = async (u) => {
  const ini = Date.now();
  while (Date.now() - ini < 90000) {
    if (await fetch(u).then((x) => x.ok, () => false)) return;
    await new Promise((f) => setTimeout(f, 250));
  }
  throw new Error(`${u} não respondeu`);
};
let api;
const ligar = async () => {
  api = spawn(PY, ['-m', 'uvicorn', 'app:app', '--app-dir', RAIZ, '--host', '127.0.0.1', '--port', '8001'], { env, stdio: 'ignore' });
  await esperarUrl('http://127.0.0.1:8001/openapi.json');
};
const desligar = () => new Promise((f) => { api.once('exit', f); api.kill(); });
const motor = (...args) => {
  const p = spawn(PY, ['-m', 'simulator', '--porta', '8001', ...args], { cwd: RAIZ, env });
  let saida = '';
  p.stdout.on('data', (d) => (saida += d));
  p.stderr.on('data', (d) => (saida += d));
  return new Promise((f) => p.once('exit', (codigo) => f({ codigo, saida: saida.trim() })));
};
const vite = spawn(process.execPath, [`${RAIZ}/web/node_modules/vite/bin/vite.js`, 'preview', '--host', '127.0.0.1', '--port', '5174', '--strictPort'], { cwd: `${RAIZ}/web`, env, stdio: 'ignore' });
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  await ligar();
  await esperarUrl('http://127.0.0.1:5174/');
  const nova = async (viewport, extra = {}) => {
    const ctx = await browser.newContext({ viewport, ...extra });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => r.erros.push(String(e)));
    page.on('console', (m) => m.type() === 'error' && r.erros.push(m.text()));
    page.on('request', (q) => q.method() !== 'GET' && r.escritas.push(JSON.parse(q.postData()).evento));
    return page;
  };
  const b = (p, name) => p.getByRole('button', { name, exact: true });
  const conexao = (p, re, timeout = 120000) => p.getByTestId('conexao').filter({ hasText: re }).waitFor({ timeout });
  // Faz o papel da pessoa: clica em "Ignorar leitura" a cada pendência, até o fim.
  const revisarAteOFim = async (p) => {
    for (;;) {
      const i = b(p, 'Ignorar leitura');
      const fim = p.getByTestId('conexao').filter({ hasText: 'Encerrada' });
      await i.and(p.locator(':enabled')).or(fim).first().waitFor({ timeout: 120000 });
      if (await fim.count()) return;
      await i.click({ timeout: 5000 }).catch(() => {});
      await p.waitForTimeout(150);
    }
  };

  const a = await nova({ width: 1440, height: 900 });
  await a.goto(APP);
  await a.getByText('Nenhuma execução neste banco.').waitFor();
  const args = ['--semente', '42', '--clientes', '8', '--arroz', '1', '--id', 'queda', '--velocidade', '4'];
  const m1 = motor(...args);
  await b(a, 'queda').click();
  await a.waitForSelector('.scene-canvas canvas');
  await b(a, 'Ignorar leitura').waitFor({ timeout: 120000 });
  await a.waitForTimeout(4000);
  await a.screenshot({ path: OUT + 'desktop-pendencia.png', fullPage: true });
  r.pendencia = { aviso: await a.getByTestId('mensagem').innerText(), retiradaBloqueada: await b(a, 'Confirmar retirada').isDisabled() };
  // Queda real da API com a pendência aberta: motor e tela precisam sobreviver.
  await desligar();
  await conexao(a, /Reconectando/);
  r.queda = await a.getByTestId('mensagem').innerText();
  await ligar();
  await conexao(a, /Ao vivo/);
  await revisarAteOFim(a);
  r.motorComQueda = await m1;
  r.final = { mensagem: await a.getByTestId('mensagem').innerText(), registros: await a.getByTestId('registros').innerText() };
  await b(a, 'Ir para o mais recente').click();
  r.final.saldos = await Promise.all(['A', 'B', 'M'].map((g) => a.getByTestId(`saldo-${g}`).innerText()));
  await a.getByRole('slider', { name: 'Instante da cena' }).fill('20000');
  await a.waitForTimeout(1500);
  await a.screenshot({ path: OUT + 'desktop-clientes.png', fullPage: true });
  // Seleção por clique direto na cena (raycast): varre até acertar um cliente ou gôndola.
  const cx = await a.locator('.scene-canvas canvas').boundingBox();
  const marcado = () => a.locator('aside [aria-pressed=true], .events-area [aria-pressed=true]').allInnerTexts();
  r.cliqueNaCena = new Set();
  for (let y = 0.3; y < 0.85; y += 0.06) for (let x = 0.25; x < 0.75; x += 0.04) {
    await a.mouse.click(cx.x + cx.width * x, cx.y + cx.height * y);
    (await marcado()).forEach((s) => r.cliqueNaCena.add(s));
  }
  r.cliqueNaCena = [...r.cliqueNaCena];

  // Mesma semente e mesmas decisões, sem queda e em outra velocidade: mesmo resumo.
  await b(a, 'Trocar').click();
  const m2 = motor(...args.map((x) => (x === 'queda' ? 'repete' : x === '4' ? '0' : x)));
  await b(a, 'repete').click();
  await revisarAteOFim(a);
  r.motorRepetido = await m2;
  const resumo = (s) => s.match(/sha256:\w+/)?.[0];
  r.resumosIguais = !!resumo(r.motorRepetido.saida) && resumo(r.motorComQueda.saida) === resumo(r.motorRepetido.saida);

  // Celular, com divergência
  const c = await nova({ width: 390, height: 844 }, { deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await c.goto(APP);
  const m3 = motor('--semente', '7', '--clientes', '3', '--divergencia', '0.5', '--id', 'movel', '--velocidade', '0');
  await b(c, 'movel').click();
  await b(c, 'Ignorar leitura').waitFor({ timeout: 120000 });
  await c.waitForTimeout(2500);
  r.mobile = await c.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth }));
  await c.screenshot({ path: OUT + 'mobile-pendencia.png', fullPage: true });
  await revisarAteOFim(c);
  r.motorMovel = (await m3).codigo;
  await c.close();

  // Cinquenta clientes
  await b(a, 'Trocar').click();
  const m4 = motor('--semente', '5', '--clientes', '50', '--intervalo', '800', '--itens', '1', '--devolucao', '1', '--id', 'cheia', '--velocidade', '0');
  await b(a, 'cheia').click();
  await revisarAteOFim(a);
  r.motorCheio = (await m4).codigo;
  let maximo = 0;
  for (let t = 10000; t <= 50000; t += 10000) {
    await a.getByRole('slider', { name: 'Instante da cena' }).fill(String(t));
    await a.waitForTimeout(900);
    const n = await a.locator('.scene-label').filter({ hasText: /^c\d/ }).count();
    if (n > maximo) { maximo = n; await a.screenshot({ path: OUT + 'desktop-loja-cheia.png' }); }
  }
  await a.getByRole('slider', { name: 'Instante da cena' }).fill('0');
  await a.waitForTimeout(500);
  r.cheia = { maximoNaCena: maximo, naCenaEmZero: await a.locator('.scene-label').filter({ hasText: /^c\d/ }).count() };
  r.escritas = [...new Set(r.escritas.map((e) => `${e.kind}:${e.decisao}`))];
} finally {
  await browser.close();
  api?.kill();
  vite.kill();
  writeFileSync(OUT + 'browser-report.json', JSON.stringify(r, null, 1) + '\n');
  console.log(JSON.stringify(r, null, 1));
}
