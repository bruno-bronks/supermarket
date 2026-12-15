import { lazy, Suspense, useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { SceneBoundary } from '../../components/SceneBoundary';
import { TopBar } from '../../components/TopBar';
import { prefersReducedMotion } from '../../motion';
import { formatClock, formatSeconds, nomeProduto } from '../../replay/format';
import { RetailApi } from '../../services/retailApi';
import { ControleAcompanhamento, type Conexao } from './acompanhamento';
import { lerLista, type Estoque, type ResumoExecucao } from './contrato';
import { montarLinha, ocorridos, ultimosPorVisita, visitantesEm } from './linhaDoTempo';
import { Registros, Revisor, Visitas } from './paineis';
import { useRelogio } from './useRelogio';

const StoreScene = lazy(() => import('../../scene/StoreScene').then((m) => ({ default: m.StoreScene })));
const apiPadrao = new RetailApi();
const INTERVALO_LISTA_MS = 3000;
const SEM_FRAMES = [] as const;
const SEM_CARRINHO = {};

const CONEXAO: Record<Conexao, { icone: string; texto: string; classe: string }> = {
  conectando: { icone: '…', texto: 'Conectando', classe: 'badge-open' },
  ao_vivo: { icone: '●', texto: 'Ao vivo', classe: 'badge-open' },
  reconectando: { icone: '⚠', texto: 'Reconectando', classe: 'badge-warn' },
  encerrada: { icone: '✔', texto: 'Encerrada', classe: 'badge-done' },
  erro: { icone: '⛔', texto: 'Interrompida', classe: 'badge-error' },
};

export function RunsApp({ api = apiPadrao }: { api?: RetailApi }) {
  const [runId, setRunId] = useState(() => new URLSearchParams(location.search).get('execucao'));
  const abrir = useCallback((id: string | null) => {
    const url = new URL(location.href);
    if (id) url.searchParams.set('execucao', id);
    else url.searchParams.delete('execucao');
    history.replaceState(null, '', url);
    setRunId(id);
  }, []);
  return runId ? <Execucao key={runId} api={api} runId={runId} onVoltar={() => abrir(null)} /> : <Lista api={api} onAbrir={abrir} />;
}

function Lista({ api, onAbrir }: { api: RetailApi; onAbrir(id: string): void }) {
  const [lista, setLista] = useState<ResumoExecucao[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    let vivo = true;
    let timer: ReturnType<typeof setTimeout>;
    const ler = async () => {
      try {
        const r = lerLista(await api.pedirJson('/v1/runs', 'revisor'));
        if (!vivo) return;
        if (r) setLista(r);
        setErro(r ? null : 'resposta fora do contrato');
      } catch (e) {
        if (vivo) setErro(e instanceof Error ? e.message : String(e));
      }
      if (vivo) timer = setTimeout(() => void ler(), INTERVALO_LISTA_MS);
    };
    void ler();
    return () => {
      vivo = false;
      clearTimeout(timer);
    };
  }, [api]);

  return (
    <div className="app">
      <TopBar storeId="rio" clock="—" total={null} modo="clientes" />
      <main id="main" className="runs-list">
        <section className="panel" aria-labelledby="runs-title">
          <h2 id="runs-title">Execuções</h2>
          {erro && <p role="alert"><span aria-hidden="true">⚠</span> Não foi possível ler as execuções: {erro}. Nova leitura em instantes.</p>}
          {lista?.length === 0 && <p>Nenhuma execução neste banco.</p>}
          {!!lista?.length && (
            <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="runs-title">
              <table className="replay-table">
                <thead>
                  <tr>
                    <th scope="col">Execução</th><th scope="col">Situação</th><th scope="col">Semente</th>
                    <th scope="col">Clientes</th><th scope="col">Registros</th>
                  </tr>
                </thead>
                <tbody>
                  {lista.map((r) => (
                    <tr key={r.run_id}>
                      <th scope="row"><button type="button" className="linklike" onClick={() => onAbrir(r.run_id)}>{r.id}</button></th>
                      <td>{r.situacao === 'aberta' ? '● Aberta' : '✔ Encerrada'}</td>
                      <td>{r.semente}</td><td>{r.parametros.clientes}</td><td>{r.cursor}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="hint">Para iniciar uma execução, use o terminal na raiz do projeto:</p>
          <pre className="command" tabIndex={0}><code>{'.\\.venv\\Scripts\\python.exe -m simulator --semente 42 --clientes 8 --arroz 1'}</code></pre>
        </section>
      </main>
    </div>
  );
}

function Execucao({ api, runId, onVoltar }: { api: RetailApi; runId: string; onVoltar(): void }) {
  const [controle, setControle] = useState<ControleAcompanhamento | null>(null);
  useEffect(() => {
    const c = new ControleAcompanhamento(api, runId);
    setControle(c);
    void c.acompanhar();
    return () => c.parar();
  }, [api, runId]);
  return controle ? <Painel key={runId} controle={controle} onVoltar={onVoltar} /> : null;
}

function Painel({ controle, onVoltar }: { controle: ControleAcompanhamento; onVoltar(): void }) {
  const x = useSyncExternalStore(controle.assinar, controle.ler);
  const encerrada = x.conexao === 'encerrada';
  const linha = useMemo(() => montarLinha(x.registros, encerrada), [x.registros, encerrada]);
  const relogio = useRelogio(linha.limite);
  const { t } = relogio;
  const [selecao, setSelecao] = useState<string | null>(null);
  const [superior, setSuperior] = useState(false);
  const [reduzir, setReduzir] = useState(prefersReducedMotion);
  const [webglError, setWebglError] = useState<string | null>(() =>
    new URLSearchParams(location.search).get('webgl') === '0' ? 'WebGL desativado pelo parâmetro ?webgl=0' : null,
  );

  // Cena e tabelas mostram o estado confirmado no instante do relógio.
  const n = ocorridos(linha.instantes, t);
  const ultimos = useMemo(() => ultimosPorVisita(x.registros, n), [x.registros, n]);
  const visitantes = useMemo(() => visitantesEm(linha, ultimos, t), [linha, ultimos, t]);
  const c = x.cabecalho;
  const planta = useMemo(() => c?.planta, [c?.run_id]); // a planta é congelada na criação; a mesma referência evita recriar a cena
  const estoque = useMemo<Estoque>(
    () =>
      n
        ? x.registros[n - 1].estoque
        : Object.fromEntries(Object.entries(c?.estoque_inicial ?? {}).map(([k, saldo]) => [k, { saldo, contagem: 'confirmada' }])),
    [x.registros, n, c],
  );
  const saldos = useMemo(() => Object.fromEntries(Object.entries(estoque).map(([k, v]) => [k, v.saldo])), [estoque]);
  const s = CONEXAO[x.conexao];

  return (
    <div className="app">
      <TopBar storeId={planta?.id ?? '—'} clock={formatClock(t)} total={null} modo="clientes" />
      <main id="main" className="layout">
        <section className="scene-area" aria-label="Cena 3D">
          <div className="scene-box">
            {webglError ? (
              <div className="scene-fallback" role="status">
                <p><span aria-hidden="true">⚠</span> Cena 3D indisponível: {webglError}.</p>
                <p>Visitas, prateleiras e revisão continuam nas tabelas.</p>
              </div>
            ) : !planta ? (
              <p className="scene-fallback">{x.mensagem}</p>
            ) : (
              <SceneBoundary onError={setWebglError}>
                <Suspense fallback={<p className="scene-fallback">Carregando cena 3D…</p>}>
                  <StoreScene
                    store={planta} frames={SEM_FRAMES} t={t} estoque={saldos} cart={SEM_CARRINHO} visitantes={visitantes}
                    selection={selecao} onSelect={setSelecao} view={superior ? 'superior' : 'orbita'} focusToken={0} resetToken={0}
                    reducedMotion={reduzir} onWebGLError={setWebglError}
                  />
                </Suspense>
              </SceneBoundary>
            )}
          </div>
        </section>

        <section className="controls-area panel" aria-labelledby="rel-title">
          <h2 id="rel-title">Relógio da cena</h2>
          <div className="playback-row">
            <button type="button" className="btn btn-primary" onClick={() => relogio.setTocando(!relogio.tocando)}>
              {relogio.tocando ? 'Pausar cena' : 'Reproduzir cena'}
            </button>
            <button type="button" className="btn" onClick={() => relogio.ir(0)}>Do início</button>
            <button type="button" className="btn" onClick={() => relogio.ir(linha.limite)}>Ir para o mais recente</button>
            <label className="field">
              Velocidade
              <select value={relogio.velocidade} onChange={(e) => relogio.setVelocidade(Number(e.currentTarget.value))}>
                {[1, 2, 4, 8].map((v) => <option key={v} value={v}>{v}×</option>)}
              </select>
            </label>
            <button type="button" className="chip" aria-pressed={superior} onClick={() => setSuperior(!superior)} disabled={!!webglError}>Vista superior</button>
            <label className="chip">
              <input type="checkbox" checked={reduzir} onChange={(e) => setReduzir(e.currentTarget.checked)} /> Reduzir movimento
            </label>
          </div>
          <div className="timeline-row">
            <div className="track">
              <input
                type="range" min={0} max={Math.max(linha.limite, 1)} step={50} value={t}
                aria-label="Instante da cena" aria-valuetext={formatSeconds(t)}
                onChange={(e) => {
                  relogio.setTocando(false);
                  relogio.ir(Number(e.currentTarget.value));
                }}
              />
            </div>
            <span className="clock-small">{formatClock(t)} / {formatClock(linha.limite)}</span>
          </div>
          <p className="hint">A cena anda até onde o trajeto de todos os clientes é conhecido. Pausar aqui não pausa a simulação.</p>
        </section>

        <aside className="side-area" aria-label="Execução e revisão">
          <section className="panel" aria-labelledby="ex-title">
            <div className="table-head">
              <h2 id="ex-title">Execução {c?.id}</h2>
              <button type="button" className="btn" onClick={onVoltar}>Trocar</button>
            </div>
            <p className="cart-status" data-testid="conexao">
              <span className={`badge ${s.classe}`}><span aria-hidden="true">{s.icone}</span> {s.texto}</span>
            </p>
            <p role="status" data-testid="mensagem">{x.mensagem}</p>
            {c && (
              <dl className="kv">
                <dt>Semente</dt><dd>{c.semente}</dd>
                <dt>Clientes</dt><dd>{c.parametros.clientes}</dd>
                <dt>Registros</dt><dd data-testid="registros">{x.registros.length}</dd>
                {encerrada && <><dt>Resumo</dt><dd><code className="hash">{c.resumo}</code></dd></>}
              </dl>
            )}
          </section>
          <Revisor x={x} onDecidir={(d, j) => void controle.decidir(d, j)} onReenviar={() => void controle.reenviarDecisao()} />
          <section className="panel" aria-labelledby="est-title">
            <h2 id="est-title">Prateleiras no instante da cena</h2>
            <ul className="cart-items">
              {planta?.gondolas.map((g) => {
                const e = g.sku ? estoque[g.sku] : null;
                return (
                  <li key={g.id}>
                    <button type="button" className="linklike" aria-pressed={selecao === g.id} onClick={() => setSelecao(selecao === g.id ? null : g.id)}>
                      {g.id} • {g.sku ? nomeProduto(g.sku) : 'Mista'}
                    </button>
                    <span className="qty" data-testid={`saldo-${g.id}`}>
                      {e ? `${e.saldo}${e.contagem === 'incerta' ? ' • ⚠ contagem incerta' : ''}` : 'sem contagem'}
                    </span>
                  </li>
                );
              })}
            </ul>
          </section>
        </aside>

        <div className="events-area"><Visitas ultimos={ultimos} selecao={selecao} onSelecionar={setSelecao} /></div>
        <div className="table-area"><Registros registros={x.registros} instantes={linha.instantes} /></div>
      </main>
    </div>
  );
}
