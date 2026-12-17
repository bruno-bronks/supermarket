import { useCallback, useState } from 'react';
import { TopBar } from '../../components/TopBar';
import { RetailApi, type Perfil } from '../../services/retailApi';
import { vinculoAtivo } from '../../services/sessao';
import { useSessao } from '../access/Portao';
import { lerLista } from '../runs/contrato';
import { PainelAnalytics } from './Analytics';
import { PainelAssistente, type Troca } from './Assistente';
import { PainelFila } from './Fila';
import { PainelPrateleiras } from './Prateleiras';
import { useConsulta } from './useApi';

const apiPadrao = new RetailApi();
// Cada área usa só a chave do seu perfil.
const AREAS = {
  fila: { texto: 'Fila de revisão', perfil: 'revisor' },
  prateleiras: { texto: 'Prateleiras', perfil: 'repositor' },
  analytics: { texto: 'Analytics', perfil: 'gestor' },
  assistente: { texto: 'Assistente', perfil: 'gestor' },
} as const satisfies Record<string, { texto: string; perfil: Perfil }>;
type Area = keyof typeof AREAS;
const TODAS = Object.keys(AREAS) as Area[];

const parametro = (k: string) => new URLSearchParams(location.search).get(k);
function gravarParametro(k: string, v: string) {
  const url = new URL(location.href);
  if (v) url.searchParams.set(k, v);
  else url.searchParams.delete(k);
  history.replaceState(null, '', url);
}

export function OperacoesApp({ api = apiPadrao }: { api?: RetailApi }) {
  const vinculo = vinculoAtivo(useSessao().sessao);
  // No piloto, só as áreas do papel em uso. A API recusa as demais de qualquer forma.
  const areas = vinculo ? TODAS.filter((a) => AREAS[a].perfil === vinculo.papel) : TODAS;
  const [escolhida, setArea] = useState<Area>(() => TODAS.find((a) => a === parametro('area')) ?? 'fila');
  const area = areas.includes(escolhida) ? escolhida : areas[0];
  const [runId, setRunId] = useState(() => parametro('execucao') ?? '');
  const [trocas, setTrocas] = useState<readonly Troca[]>([]);
  const { perfil } = AREAS[area];
  const { dados: lista, erro } = useConsulta(api, '/v1/runs', perfil, lerLista, useCallback(() => 3000, []));

  return (
    <div className="app">
      <TopBar storeId={vinculo?.loja ?? 'rio'} clock="—" total={null} modo="operacoes" />
      <main id="main" className="ops">
        <section className="panel ops-head" aria-label="Execução e área">
          <label className="field">
            Execução
            <select
              value={runId}
              onChange={(e) => {
                gravarParametro('execucao', e.currentTarget.value);
                setRunId(e.currentTarget.value);
              }}
            >
              <option value="">Escolha uma execução</option>
              {runId && !lista?.some((r) => r.run_id === runId) && <option value={runId}>{runId}</option>}
              {lista?.map((r) => (
                <option key={r.run_id} value={r.run_id}>{r.id} • {r.situacao} • {r.parametros.clientes} clientes</option>
              ))}
            </select>
          </label>
          <div className="playback-row" role="group" aria-label="Área">
            {areas.map((a) => (
              <button
                key={a} type="button" className="chip" aria-pressed={area === a}
                onClick={() => {
                  gravarParametro('area', a);
                  setArea(a);
                }}
              >
                {AREAS[a].texto}
              </button>
            ))}
          </div>
          <p className="hint">Perfil em uso: <code>{perfil}</code>.</p>
          {erro && <p role="alert"><span aria-hidden="true">⚠</span> Não foi possível ler as execuções: {erro}.</p>}
        </section>
        {!runId ? (
          <section className="panel">
            <p>{lista?.length === 0 ? 'Nenhuma execução neste banco.' : 'Escolha uma execução para ver seus dados.'}</p>
            <p className="hint">Para gerar uma execução com fila, use o terminal na raiz do projeto:</p>
            <pre className="command" tabIndex={0}><code>{'.\\.venv\\Scripts\\python.exe -m simulator --clientes 12 --divergencia 0.3 --arroz 4 --pausa visita'}</code></pre>
          </section>
        ) : area === 'fila' ? (
          <PainelFila key={runId} api={api} runId={runId} />
        ) : area === 'prateleiras' ? (
          <PainelPrateleiras key={runId} api={api} runId={runId} />
        ) : area === 'assistente' ? (
          <PainelAssistente key={runId} api={api} runId={runId} lista={lista ?? []} trocas={trocas} setTrocas={setTrocas} />
        ) : (
          <PainelAnalytics key={runId} api={api} runId={runId} lista={lista ?? []} />
        )}
      </main>
    </div>
  );
}
