import { lazy, Suspense, useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { SceneBoundary } from '../../components/SceneBoundary';
import { TopBar } from '../../components/TopBar';
import { VisitCart } from '../../components/VisitCart';
import { prefersReducedMotion } from '../../motion';
import { formatClock } from '../../replay/format';
import type { Store } from '../../replay/types';
import { RetailApi } from '../../services/retailApi';
import { ControleExecucao } from './execucao';
import { PainelEstoque, PainelExecucao, PainelIndicadores, PainelRevisor, TabelaComandos } from './paineis';
import { CENARIOS, ESTADO_VAZIO, quadrosDaCena, type CenarioId } from './roteiro';
import { usePercurso } from './usePercurso';

const StoreScene = lazy(() => import('../../scene/StoreScene').then((m) => ({ default: m.StoreScene })));

// Vive fora do componente: alternar para o replay e voltar não perde a execução.
const controlePadrao = new ControleExecucao(new RetailApi());

export function ConnectedApp({ store, controle = controlePadrao }: { store: Store; controle?: ControleExecucao }) {
  const x = useSyncExternalStore(controle.assinar, controle.ler);
  const percurso = usePercurso(x ? x.roteiro[x.passoAtual].t_ms : 0);
  const { t, andando, andarAte } = percurso;

  const [cenario, setCenario] = useState<CenarioId>('divergencia');
  const [auto, setAuto] = useState(false);
  const [velocidade, setVelocidade] = useState(2);
  const [perdas, setPerdas] = useState(controle.api.perdasDeRetorno);
  const [selecao, setSelecao] = useState<string | null>(null);
  const [reduzir, setReduzir] = useState(prefersReducedMotion);
  const [webglError, setWebglError] = useState<string | null>(() =>
    new URLSearchParams(location.search).get('webgl') === '0' ? 'WebGL desativado pelo parâmetro ?webgl=0' : null,
  );

  const situacao = x?.situacao ?? null;
  const estado = x?.estado ?? ESTADO_VAZIO;
  // O contador de perdas é consumido pelo cliente HTTP a cada retorno descartado.
  useEffect(() => setPerdas(controle.api.perdasDeRetorno), [x, controle]);

  const avancar = useCallback(() => {
    const e = controle.ler();
    if (e?.situacao !== 'pronta' || e.proximoPasso === null) return;
    andarAte(e.roteiro[e.proximoPasso].t_ms, velocidade, reduzir, () => void controle.avancar());
  }, [controle, andarAte, velocidade, reduzir]);

  // Automático: encadeia comandos confirmados e para em qualquer outra situação.
  useEffect(() => {
    if (!auto || andando) return;
    if (situacao === 'pronta') avancar();
    else if (situacao !== 'enviando') setAuto(false);
  }, [auto, andando, situacao, x, avancar]);

  const nova = () => {
    if (!controle.iniciar(cenario)) return;
    percurso.cancelar();
    percurso.ir(0);
    setAuto(false);
    setSelecao(null);
  };

  const frames = useMemo(() => {
    if (!x) return quadrosDaCena([{ t_ms: 0, xz: store.entrada }], 0, new Map(), store);
    const alvo = andando && x.proximoPasso !== null ? x.proximoPasso : x.passoAtual;
    return quadrosDaCena(x.roteiro, alvo, new Map(x.registros.map((r) => [r.passo, r])), store);
  }, [x, andando, store]);
  const estoque = frames[frames.length - 1].estoque;
  const visita = x?.runId ?? 'sem execução';

  return (
    <div className="app">
      <TopBar storeId={store.id} clock={formatClock(t)} total={x ? estado.total_centavos : null} modo="conectado" visita="confirmado" />
      <main id="main" className="layout">
        <section className="scene-area" aria-label="Cena 3D">
          <div className="scene-box">
            {webglError ? (
              <div className="scene-fallback" role="status">
                <p><span aria-hidden="true">⚠</span> Cena 3D indisponível: {webglError}.</p>
                <p>O simulador continua nos painéis e na tabela de comandos.</p>
              </div>
            ) : (
              <SceneBoundary onError={setWebglError}>
                <Suspense fallback={<p className="scene-fallback">Carregando cena 3D…</p>}>
                  <StoreScene
                    store={store} frames={frames} t={t} estoque={estoque} cart={estado.cart}
                    selection={selecao} onSelect={setSelecao} view="orbita" focusToken={0} resetToken={0}
                    reducedMotion={reduzir} onWebGLError={setWebglError} rotuloCliente="Simulado"
                  />
                </Suspense>
              </SceneBoundary>
            )}
          </div>
        </section>

        <section className="controls-area panel" aria-labelledby="sim-title">
          <h2 id="sim-title">Simulador</h2>
          <div className="playback-row">
            <label className="field">
              Cenário
              <select value={cenario} onChange={(e) => setCenario(e.currentTarget.value as CenarioId)}>
                {Object.entries(CENARIOS).map(([id, c]) => <option key={id} value={id}>{c.nome}</option>)}
              </select>
            </label>
            <button type="button" className="btn" onClick={nova} disabled={situacao === 'enviando' || x?.consultando}>Nova execução</button>
            <button type="button" className="btn btn-primary" onClick={avancar} disabled={situacao !== 'pronta' || andando || auto}>
              Próximo comando
            </button>
            <button type="button" className="btn" aria-pressed={auto} onClick={() => setAuto((v) => !v)} disabled={!auto && situacao !== 'pronta'}>
              {auto ? 'Parar automático' : 'Automático'}
            </button>
          </div>
          <p className="hint">{CENARIOS[cenario].descricao}</p>
          <div className="playback-row">
            <label className="field">
              Velocidade
              <select value={velocidade} onChange={(e) => setVelocidade(Number(e.currentTarget.value))}>
                {[1, 2, 4].map((v) => <option key={v} value={v}>{v}×</option>)}
              </select>
            </label>
            <label className="field">
              Falha simulada no próximo envio
              <select
                value={perdas}
                onChange={(e) => {
                  controle.api.perdasDeRetorno = Number(e.currentTarget.value);
                  setPerdas(controle.api.perdasDeRetorno);
                }}
              >
                <option value={0}>Nenhuma</option>
                <option value={1}>Perder 1 retorno</option>
                {perdas === 2 && <option value={2}>Perder 2 retornos</option>}
                <option value={3}>Perder 3 retornos</option>
              </select>
            </label>
            <label className="chip">
              <input type="checkbox" checked={reduzir} onChange={(e) => setReduzir(e.currentTarget.checked)} /> Reduzir movimento
            </label>
          </div>
        </section>

        <aside className="side-area" aria-label="Execução e revisão">
          <PainelExecucao
            x={x}
            andando={andando}
            onReenviar={() => void controle.reenviar()}
            onReconciliar={() => void controle.reconciliar()}
          />
          <PainelRevisor
            x={x}
            onConsultar={() => void controle.consultarEvidencia()}
            onDecidir={(d) => void controle.decidir(d)}
          />
          <VisitCart frame={{ estado }} visita={visita} />
          <PainelEstoque store={store} estoque={estoque} selecao={selecao} onSelecionar={setSelecao} />
        </aside>

        <div className="events-area">
          <TabelaComandos x={x} />
        </div>
        <div className="table-area">
          <PainelIndicadores api={controle.api} encerrada={situacao === 'encerrada' ? x!.runId : null} />
        </div>
      </main>
    </div>
  );
}
