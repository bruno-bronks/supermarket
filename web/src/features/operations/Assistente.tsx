import { useState, type Dispatch, type FormEvent, type SetStateAction } from 'react';
import { nomeProduto } from '../../replay/format';
import { ApiError, type RetailApi } from '../../services/retailApi';
import type { ResumoExecucao } from '../runs/contrato';
import { hora } from './comum';
import { lerResposta, type Resposta, type SituacaoResposta } from './contrato';

const EXEMPLOS = ['Qual a conversão do café?', 'O que preciso repor primeiro?', 'Quais os motivos das revisões?', 'Compare as duas execuções', 'Por que o café foi devolvido?'];
const SITUACAO: Record<SituacaoResposta, { icone: string; texto: string; classe: string }> = {
  respondida: { icone: '✓', texto: 'Respondida', classe: 'badge-done' },
  sem_amostra: { icone: '∅', texto: 'Sem amostra', classe: 'badge-open' },
  desconhecida: { icone: '?', texto: 'Motivo desconhecido', classe: 'badge-open' },
  recusada: { icone: '⊘', texto: 'Recusada', classe: 'badge-warn' },
  esclarecer: { icone: '?', texto: 'Precisa de esclarecimento', classe: 'badge-warn' },
  interrompida: { icone: '⚠', texto: 'Interrompida', classe: 'badge-warn' },
};

export interface Troca {
  n: number;
  pergunta: string;
  execucao: string;
  em: string;
  resposta: Resposta;
}

const numero = (v: number) => v.toLocaleString('pt-BR', { maximumFractionDigits: 4 });
const MEDIDA: Record<string, string> = {
  conversao: 'conversão', desistencia: 'desistência', fracao_devolvida: 'fração devolvida', devolucoes: 'devoluções', minimo: 'mínimo',
  abaixo_minimo: 'tempo abaixo do mínimo', ruptura: 'tempo com prateleira vazia', incerta: 'tempo com contagem incerta',
  divergencia: 'divergência', sinal_unico: 'um só sensor', confianca: 'baixa confiança', pendencias_abertas: 'pendências abertas',
  espera_mais_antiga: 'espera da mais antiga', prob_devolucao: 'probabilidade de devolução', prob_divergencia: 'probabilidade de divergência',
};
const MAX_TROCAS = 30;

/** As respostas ficam só na memória da página. Tudo é mostrado como texto puro. */
export function PainelAssistente({ api, runId, lista, trocas, setTrocas }: {
  api: RetailApi; runId: string; lista: readonly ResumoExecucao[]; trocas: readonly Troca[]; setTrocas: Dispatch<SetStateAction<readonly Troca[]>>;
}) {
  const [pergunta, setPergunta] = useState('');
  const [outra, setOutra] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const nome = (id: string) => lista.find((r) => r.run_id === id)?.id ?? id;

  const perguntar = async (texto: string) => {
    if (enviando || !texto.trim()) return;
    setEnviando(true);
    setErro(null);
    try {
      const corpo = JSON.stringify({ pergunta: texto, run_id: runId, comparar_com: outra || null });
      const resposta = lerResposta(await api.pedirJson('/v1/assistant', 'gestor', corpo));
      if (!resposta) throw new Error('resposta fora do contrato');
      const execucao = outra ? `${nome(runId)}, comparação com ${nome(outra)}` : nome(runId);
      setTrocas((x) => [{ n: (x[0]?.n ?? 0) + 1, pergunta: texto, execucao, em: new Date().toISOString(), resposta }, ...x].slice(0, MAX_TROCAS));
      setPergunta('');
    } catch (e) {
      setErro(e instanceof ApiError && e.status ? `${e.detalhe} (HTTP ${e.status})` : e instanceof Error ? e.message : String(e));
    } finally {
      setEnviando(false);
    }
  };
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    void perguntar(pergunta);
  };

  return (
    <>
      <section className="panel" aria-labelledby="as-title">
        <h2 id="as-title">Assistente</h2>
        <p>Responde a um conjunto limitado de perguntas sobre vendas, reposição, divergências e comparação de execuções. Só lê dados agregados e não altera nada.</p>
        <form className="as-form" onSubmit={enviar}>
          <label className="field as-pergunta">
            Pergunta
            <input type="text" maxLength={300} value={pergunta} onChange={(e) => setPergunta(e.currentTarget.value)} autoComplete="off" />
          </label>
          <label className="field">
            Comparar com
            <select value={outra} onChange={(e) => setOutra(e.currentTarget.value)}>
              <option value="">Nenhuma</option>
              {lista.filter((r) => r.run_id !== runId).map((r) => <option key={r.run_id} value={r.run_id}>{r.id}</option>)}
            </select>
          </label>
          <button type="submit" className="btn btn-primary" disabled={enviando || !pergunta.trim()}>Perguntar</button>
        </form>
        <div className="playback-row" role="group" aria-label="Exemplos de pergunta">
          {EXEMPLOS.map((x) => <button key={x} type="button" className="chip" disabled={enviando} onClick={() => void perguntar(x)}>{x}</button>)}
        </div>
        <p role="status" className="hint">{enviando ? 'Consultando…' : trocas[0] ? `Última resposta às ${hora(trocas[0].em)}.` : 'Nenhuma pergunta feita ainda.'}</p>
        {erro && (
          <p role="alert">
            <span className="badge badge-warn"><span aria-hidden="true">⚠</span> Falha</span>{' '}
            {erro}. {trocas[0] ? `A última resposta obtida é das ${hora(trocas[0].em)} e pode estar atrasada.` : 'Ainda não há nenhum resultado.'}
          </p>
        )}
      </section>
      {trocas.length > 0 && (
        <ol className="as-lista" aria-label="Respostas, da mais recente para a mais antiga">
          {trocas.map((t) => <li key={t.n} className="panel"><Cartao troca={t} /></li>)}
        </ol>
      )}
    </>
  );
}

function Cartao({ troca: { pergunta, execucao, em, resposta: r } }: { troca: Troca }) {
  const s = SITUACAO[r.situacao];
  return (
    <>
      <h3>{pergunta}</h3>
      <p className="hint">{execucao} • {hora(em)}</p>
      <p><span className={`badge ${s.classe}`}><span aria-hidden="true">{s.icone}</span> {s.texto}</span></p>
      <p className="as-texto">{r.texto}</p>
      {r.avisos.length > 0 && <ul className="hint">{r.avisos.map((a) => <li key={a}>{a}</li>)}</ul>}
      {r.leituras.length > 0 && (
        <details>
          <summary>Origem dos números</summary>
          {r.leituras.map((l, i) => (
            <div key={i}>
              <p className="hint">
                <code>{l.ferramenta}</code> em <code>{l.run_id}</code>, cursor {l.cursor}, lida às {hora(l.lida_em)}, regra {l.regra}.
              </p>
              <div className="table-wrap scroll" tabIndex={0} role="region" aria-label={`Valores da leitura ${i + 1}`}>
                <table className="replay-table">
                  <thead><tr><th scope="col">Medida</th><th scope="col">Produto ou zona</th><th scope="col">Valor</th><th scope="col">Contagem</th></tr></thead>
                  <tbody>
                    {l.valores.map((v, k) => (
                      <tr key={k}>
                        <th scope="row">{MEDIDA[v.nome] ?? v.nome.replaceAll('_', ' ')}</th>
                        <td>{v.sku ? nomeProduto(v.sku) : v.zona ?? '—'}</td>
                        <td>{v.valor === null ? 'sem amostra' : typeof v.valor === 'number' ? `${numero(v.valor)}${v.unidade ? ` ${v.unidade}` : ''}` : v.valor}</td>
                        <td>{v.denominador === undefined ? '—' : `${v.numerador} de ${v.denominador}`}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </details>
      )}
      <p className="hint">{r.custo.leituras} {r.custo.leituras === 1 ? 'leitura' : 'leituras'} • {r.custo.duracao_ms} ms • gasto externo R$ {(r.custo.gasto_centavos / 100).toFixed(2).replace('.', ',')}</p>
    </>
  );
}
