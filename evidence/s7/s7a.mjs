// Verificação S7A no navegador: provedor falso (9000), API em modo piloto (8001) e build servido por vite preview (5174).
// Banco e documentos ficam em pasta temporária. Rode npm run build antes. Requer playwright-core fora do projeto.
// Uso: node s7a.mjs <raiz do projeto>
import { execFileSync, spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright-core';
const [RAIZ] = process.argv.slice(2);
const OUT = import.meta.dirname;
const APP = 'http://127.0.0.1:5174';
const PY = process.platform === 'win32' ? `${RAIZ}/.venv/Scripts/python.exe` : `${RAIZ}/.venv/bin/python`;
const pasta = mkdtempSync(join(tmpdir(), 'retail-s7a-'));
mkdirSync(join(pasta, 'docs'));
for (const a of ['operacao', 'privacidade', 'qualidade']) writeFileSync(join(pasta, 'docs', `bancada-${a}.md`), `# Documento fictício de ${a}\n\n<img src=x onerror=alert(1)> Texto de teste, sem valor.\n`);
const env = {
  ...process.env, PYTHONUTF8: '1', RETAIL_API_PORT: '8001', RETAIL_MODO: 'piloto', RETAIL_DB: join(pasta, 'p.sqlite'), RETAIL_DOCUMENTOS: join(pasta, 'docs'),
  RETAIL_ORIGEM: APP, OIDC_EMISSOR: 'http://127.0.0.1:9000', OIDC_CLIENTE: 'retail-teste', RETAIL_PROVEDOR_TESTE: '1',
};
const filhos = [];
const subir = (cmd, args, cwd) => { const p = spawn(cmd, args, { cwd, env, stdio: 'ignore' }); filhos.push(p); return p; };
const idp = subir(PY, ['-m', 'simulator.provedor_falso', '--porta', '9000', '--retorno', `${APP}/v1/auth/callback`], RAIZ);
subir(PY, ['-m', 'uvicorn', 'app:app', '--host', '127.0.0.1', '--port', '8001'], RAIZ);
subir(process.execPath, [`${RAIZ}/web/node_modules/vite/bin/vite.js`, 'preview', '--host', '127.0.0.1', '--port', '5174', '--strictPort'], `${RAIZ}/web`);
const acesso = (...a) => execFileSync(PY, ['-m', 'acesso', ...a], { cwd: RAIZ, env, encoding: 'utf8' }).trim();
const r = { erros: [], externos: [], chavePublicaEnviada: 0 };
let browser;
try {
  for (const u of [`${APP}/v1/auth/session`, 'http://127.0.0.1:9000/jwks'])
    for (let i = 0; !(await fetch(u).then((x) => x.ok, () => false)); i++) {
      if (i > 120) throw new Error(`${u} não respondeu`);
      await new Promise((f) => setTimeout(f, 250));
    }
  browser = await chromium.launch({ channel: 'chrome', headless: true });
  const nova = async (viewport = { width: 1440, height: 900 }) => {
    const ctx = await browser.newContext({ viewport });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => r.erros.push(String(e)));
    page.on('dialog', (d) => { r.erros.push('diálogo: ' + d.message()); void d.dismiss(); });
    page.on('request', (q) => {
      if (!/^(http:\/\/127\.0\.0\.1:(5174|9000)|data:|blob:)/.test(q.url())) r.externos.push(q.url());
      if ('x-demo-key' in q.headers()) r.chavePublicaEnviada++;
    });
    return page;
  };
  const entrar = async (p, nome) => {
    await p.goto(`${APP}/?modo=acesso`);
    await p.getByRole('link', { name: 'Entrar' }).click();
    await p.getByRole('link', { name: nome }).click();
    await p.waitForURL(`${APP}/?modo=acesso`);
    await p.getByRole('button', { name: 'Sair' }).waitFor();
    return p.locator('dd code').first().innerText();
  };

  // 1. Quem entra sem vínculo não vê nada.
  const ana = await nova();
  const idAna = await entrar(ana, /Ana/);
  r.semVinculo = await ana.getByRole('status').first().innerText();
  const [cookie] = (await ana.context().cookies()).filter((c) => c.name === '__Host-sessao');
  r.cookie = { httpOnly: cookie.httpOnly, secure: cookie.secure, sameSite: cookie.sameSite, visivelNaPagina: (await ana.evaluate(() => document.cookie)) !== '' };
  r.guardadoNoNavegador = await ana.evaluate(() => localStorage.length + sessionStorage.length);

  // 2. Primeiro administrador pela máquina; os demais, pela tela.
  acesso('vincular', idAna, 'rio', 'administrador');
  await ana.reload();
  await ana.getByRole('button', { name: 'rio • administrador' }).click();
  const bia = await nova({ width: 390, height: 844 });
  const idBia = await entrar(bia, /Bia/);
  const cartao = ana.locator('.ops-cards > li', { hasText: idBia });
  await cartao.getByLabel('Papel').selectOption('aprovador');
  await cartao.getByLabel('Área').selectOption('privacidade');
  await cartao.getByRole('button', { name: 'Dar acesso' }).click();
  await cartao.getByRole('button', { name: /Retirar aprovador de privacidade/ }).waitFor();
  await ana.screenshot({ path: `${OUT}/desktop-administrador.png`, fullPage: true });

  // 3. Aprovadora lê e decide pelo teclado, em tela pequena. O provedor falso nunca libera.
  await bia.reload();
  await bia.getByRole('button', { name: 'rio • aprovador de privacidade' }).press('Enter');
  await bia.getByRole('button', { name: 'Ler documento de Privacidade' }).press('Enter');
  await bia.getByText('Texto de teste, sem valor').waitFor();
  await bia.getByLabel(/Li esta versão/).press('Space');
  await bia.getByLabel(/Justificativa/).fill('Li o documento fictício por inteiro.');
  await bia.getByRole('button', { name: 'Aprovar' }).press('Enter');
  await bia.getByText('Aprovação registrada.').waitFor();
  await bia.getByText(/provedor de teste/).waitFor();
  r.bancada = await bia.getByTestId('escopo-bancada').locator('h3').innerText();
  r.celular = await bia.evaluate(() => ({ rolagemHorizontal: document.documentElement.scrollWidth > innerWidth }));
  await bia.screenshot({ path: `${OUT}/celular-aprovacao.png`, fullPage: true });
  try { execFileSync(PY, ['-m', 'aprovacoes', 'rio', 'bancada'], { cwd: RAIZ, env, encoding: 'utf8', stdio: 'pipe' }); r.verificador = 'liberado'; } catch (e) { r.verificador = e.stderr.trim(); }

  // 4. Página de outra origem, no mesmo computador, não consegue escrever com a sessão da pessoa.
  const mal = await bia.context().newPage();
  await mal.goto('http://127.0.0.1:9000/jwks');
  const enviado = mal.waitForResponse((x) => x.url().endsWith('/v1/auth/logout'));
  await mal.evaluate((u) => fetch(`${u}/v1/auth/logout`, { method: 'POST', mode: 'no-cors', credentials: 'include' }), APP);
  const resposta = await enviado;
  r.outraOrigem = { status: resposta.status(), cookieFoiEnviado: ((await resposta.request().allHeaders()).cookie ?? '').includes('__Host-sessao') };
  await mal.close();
  await bia.reload();
  r.sessaoResistiu = await bia.getByRole('button', { name: 'Sair' }).isVisible().catch(() => false) || await bia.getByRole('button', { name: 'Sair' }).waitFor().then(() => true);

  // 5. Retirada do acesso fecha a tela de quem estava usando.
  await ana.getByRole('button', { name: /Retirar aprovador de privacidade/ }).click();
  const t0 = Date.now();
  await bia.getByText('Você ainda não tem acesso a nenhuma loja', { exact: false }).waitFor({ timeout: 15000 });
  r.retiradaMs = Date.now() - t0;
  await bia.goto(`${APP}/?modo=operacoes`);
  r.semAcesso = await bia.getByRole('heading', { level: 1 }).innerText();

  // 6. Sair, e provedor fora do ar.
  await ana.getByRole('button', { name: 'Sair' }).click();
  await ana.getByRole('link', { name: 'Entrar' }).waitFor();
  const fim = new Promise((f) => idp.once('exit', f));
  idp.kill();
  await fim;
  await ana.getByRole('link', { name: 'Entrar' }).click();
  r.provedorFora = await ana.getByRole('alert').innerText();
} finally {
  await browser?.close();
  for (const p of filhos) p.kill();
  await new Promise((f) => setTimeout(f, 1000));
  rmSync(pasta, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
}
writeFileSync(`${OUT}/browser-report.json`, JSON.stringify(r, null, 1) + '\n');
console.log(JSON.stringify(r, null, 1));
