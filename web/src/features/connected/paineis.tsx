import { useCallback, useEffect, useState } from 'react';
import { describeEvent, formatBRL, nomeProduto } from '../../replay/format';
import type { Store } from '../../replay/types';
import type { Indicadores, RetailApi } from '../../services/retailApi';
import type { Decisao, Execucao, Registro, Situacao } from './execucao';
import { CENARIOS } from './roteiro';

const SITUACAO: Record<Situacao, { icone: string; texto: string; classe: string }> = {
  pronta: { icone: '●', texto: 'Pronta', classe: 'badge-open' },
  enviando: { icone: '⇄', texto: 'Enviando', classe: 'badge-open' },
  revisao: { icone: '⚠', texto: 'Aguardando revisão', classe: 'badge-warn' },
  fora_sincronia: { icone: '⚠', texto: 'Fora de sincronia', classe: 'badge-warn' },
  suspensa: { icone: '⏸', texto: 'Suspensa por conflito', classe: 'badge-warn' },
  interrompida: { icone: '⛔', texto: 'Interrompida', classe: 'badge-error' },
  encerrada: { icone: '✔', texto: 'Encerrada', classe: 'badge-done' },
};

export function PainelExecucao({ x, andando, onReenviar, onReconciliar }: {
  x: Execucao | null;
  andando: boolean;
  onReenviar(): void;
  onReconciliar(): void;
}) {
  const s = x && SITUACAO[x.situacao];
  return (
    <section className="panel" aria-labelledby="exec-title">
      <h2 id="exec-title">Execução</h2>
      {x && s ? (
        <>
          <p className="cart-status" data-testid="situacao">
            <span className={`badge ${s.classe}`}><span aria-hidden="true">{s.icone}</span> {andando ? 'Caminhando' : s.texto}</span>
          </p>
          <dl className="kv">
            <dt>Sessão</dt><dd><code data-testid="run-id">{x.runId}</code></dd>
            <dt>Cenário</dt><dd>{CENARIOS[x.cenario].nome}</dd>
            <dt>Sequência</dt><dd>{x.estado?.seq ?? 'nenhum comando confirmado'}</dd>
          </dl>
        </>
      ) : (
        <p className="muted">Escolha um cenário e use “Nova execução”. Cada execução grava uma visita nova no banco local da API.</p>
      )}
      <p role="status" data-testid="mensagem">{x?.mensagem}</p>
      {x?.situacao === 'fora_sincronia' && (
        <button type="button" className="btn btn-primary" onClick={onReenviar}>Reenviar o mesmo comando</button>
      )}
      {x?.situacao === 'suspensa' && (
        <button type="button" className="btn btn-primary" onClick={onReconciliar} disabled={x.consultando}>Reconciliar com a API</button>
      )}
    </section>
  );
}

const DECISOES: { id: Decisao; rotulo: string }[] = [
  { id: 'pegar', rotulo: 'Confirmar retirada' },
  { id: 'devolver', rotulo: 'Confirmar devolução' },
  { id: 'ignorar', rotulo: 'Ignorar leitura' },
];
const LEITURA: Record<string, string> = { pegar: 'pegar', devolver: 'devolver' };

export function PainelRevisor({ x, onConsultar, onDecidir }: {
  x: Execucao | null;
  onConsultar(): void;
  onDecidir(d: Decisao): void;
}) {
  const emRevisao = x?.situacao === 'revisao';
  const p = emRevisao ? x.evidencia?.pending : null;
  return (
    <section className={`panel${emRevisao ? ' review' : ''}`} aria-labelledby="rev-title">
      <h2 id="rev-title">Revisor humano</h2>
      {!emRevisao && <p className="muted">Nenhuma pendência para decidir.</p>}
      {emRevisao && !p && (
        <>
          <p>O saldo está mantido e a saída fica bloqueada até a decisão.</p>
          <button type="button" className="btn btn-primary" onClick={onConsultar} disabled={x.consultando}>Consultar evidência</button>
        </>
      )}
      {emRevisao && p && (
        <>
          <dl className="kv">
            <dt>Evento</dt><dd><code>{String(p.id)}</code></dd>
            <dt>Produto</dt><dd>{nomeProduto(String(p.sku))}</dd>
            <dt>Câmera</dt><dd>{LEITURA[String(p.camera)] ?? 'sem leitura'}</dd>
            <dt>Balança</dt><dd>{LEITURA[String(p.balanca)] ?? 'sem leitura'}</dd>
            <dt>Confiança</dt><dd>{typeof p.confianca === 'number' ? p.confianca.toLocaleString('pt-BR', { minimumFractionDigits: 2 }) : '—'}</dd>
            <dt>No carrinho antes</dt><dd>{x.evidencia!.cart[String(p.sku)] ?? 0}</dd>
          </dl>
          <div className="decisions" role="group" aria-label="Decisão do revisor">
            {DECISOES.map((d) => (
              <button key={d.id} type="button" className="btn" onClick={() => onDecidir(d.id)}>{d.rotulo}</button>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

export function PainelEstoque({ store, estoque, selecao, onSelecionar }: {
  store: Store;
  estoque: Record<string, number>;
  selecao: string | null;
  onSelecionar(id: string | null): void;
}) {
  return (
    <section className="panel" aria-labelledby="est-title">
      <h2 id="est-title">Prateleiras nesta execução</h2>
      <ul className="cart-items">
        {store.gondolas.map((g) => (
          <li key={g.id}>
            <button type="button" className="linklike" aria-pressed={selecao === g.id} onClick={() => onSelecionar(selecao === g.id ? null : g.id)}>
              {g.id} • {g.sku ? nomeProduto(g.sku) : 'Mista'}
            </button>
            <span className="qty">{g.sku ? `${estoque[g.sku]} (mín. ${g.minimo})` : 'sem contagem'}</span>
          </li>
        ))}
      </ul>
      <p className="hint">Projeção: planta menos carrinho confirmado desta visita. A API v0.2 não controla estoque.</p>
    </section>
  );
}

function descrever({ evento: e, estado }: Registro): string {
  if (e.kind === 'revisar') return `Revisão: ${DECISOES.find((d) => d.id === e.decisao)?.rotulo.toLowerCase()}`;
  const conflito = e.camera !== e.balanca;
  // Pendente não é movimento: nada foi pego nem devolvido até a revisão.
  if (estado.pending?.id === e.id && !conflito) return `Leitura com baixa confiança: ${nomeProduto(e.sku).toLowerCase()}`;
  return describeEvent(e.kind, e.sku ?? null, conflito ? 'conflito' : (e.camera ?? null));
}

export function TabelaComandos({ x }: { x: Execucao | null }) {
  return (
    <section className="panel" aria-labelledby="cmd-title">
      <h2 id="cmd-title">Comandos confirmados pela API</h2>
      {!x?.registros.length ? (
        <p className="muted">Nenhum comando confirmado.</p>
      ) : (
        <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="cmd-title">
          <table className="replay-table">
            <thead>
              <tr>
                <th scope="col">ID</th><th scope="col">Perfil</th><th scope="col">Ação</th>
                <th scope="col">Tentativas</th><th scope="col">Retorno</th><th scope="col">Total</th>
              </tr>
            </thead>
            <tbody>
              {x.registros.map((r) => (
                <tr key={r.evento.id}>
                  <td><code>{r.evento.id}</code></td>
                  <td>{r.perfil}</td>
                  <td>{descrever(r)}</td>
                  <td>{r.tentativas}</td>
                  <td>{r.duplicado ? '↻ já gravado' : r.estado.pending ? '⚠ pendente' : '✔ aplicado'}</td>
                  <td>{formatBRL(r.estado.total_centavos)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

const pct = (v: number | null) => (v === null ? 'sem amostra' : v.toLocaleString('pt-BR', { style: 'percent', maximumFractionDigits: 1 }));

export function PainelIndicadores({ api, encerrada }: { api: RetailApi; encerrada: string | null }) {
  const [dados, setDados] = useState<{ r: Indicadores; hora: string } | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [lendo, setLendo] = useState(false);

  const atualizar = useCallback(async () => {
    setLendo(true);
    setErro(null);
    try {
      setDados({ r: await api.indicadores(), hora: new Date().toLocaleTimeString('pt-BR') });
    } catch (e) {
      setErro(e instanceof Error ? e.message : String(e));
    } finally {
      setLendo(false);
    }
  }, [api]);

  useEffect(() => {
    if (encerrada) void atualizar();
  }, [encerrada, atualizar]);

  return (
    <section className="panel" aria-labelledby="ind-title">
      <div className="table-head">
        <h2 id="ind-title">Funil da loja na API</h2>
        <button type="button" className="btn" onClick={() => void atualizar()} disabled={lendo}>Atualizar</button>
      </div>
      <p className="hint">
        Todas as visitas encerradas neste banco, inclusive as de outras execuções. Não inclui o replay V01.
        {dados && ` Leitura das ${dados.hora}.`}
      </p>
      {erro && <p role="alert"><span aria-hidden="true">⚠</span> Leitura falhou: {erro}.{dados && ' A tabela abaixo é da leitura anterior.'}</p>}
      {dados && (
        <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="ind-title">
          <table className="replay-table">
            <thead>
              <tr>
                <th scope="col">Produto</th><th scope="col">Visitas com retirada</th><th scope="col">Retiradas</th>
                <th scope="col">Devoluções</th><th scope="col">Visitas com compra simulada</th><th scope="col">Conversão</th>
              </tr>
            </thead>
            <tbody>
              {dados.r.funil.map((l) => (
                <tr key={l.sku}>
                  <th scope="row">{nomeProduto(l.sku)}</th>
                  <td>{l.sessoes_com_retirada}</td><td>{l.retiradas}</td><td>{l.devolucoes}</td>
                  <td>{l.sessoes_com_compra_simulada}</td><td>{pct(l.conversao)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
