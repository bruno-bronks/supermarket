import { useCallback, useState } from 'react';
import type { RetailApi } from '../../services/retailApi';
import { AREAS, type Area, type Vinculo } from '../../services/sessao';
import { Retorno } from '../operations/comum';
import { useComando, useConsulta } from '../operations/useApi';

interface Registro {
  decisao: 'aprovar' | 'recusar';
  pessoa: string;
  nome: string | null;
  em: number;
  vence: number;
  justificativa: string;
}
interface Escopo {
  escopo: 'bancada' | 'loja';
  liberado: boolean;
  motivos: string[];
  mesma_pessoa: boolean;
  areas: Record<Area, { situacao: string; documento: string | null; decisao: Registro | null }>;
}
interface Estado {
  loja: string;
  escopos: Escopo[];
  historico: (Registro & { id: string; escopo: string; area: Area })[];
}
interface Documento {
  texto: string;
  documento: string;
  regra: string;
  campanha: string | null;
}
const ESCOPOS = { bancada: 'Bancada', loja: 'Loja' };
const CHAVES = Object.keys(AREAS) as Area[];
const data = (s: number) => new Date(s * 1000).toLocaleDateString('pt-BR');
const quem = (r: Registro) => r.nome || r.pessoa;

function lerEstado(v: unknown): Estado | null {
  const x = v as Estado | null;
  return x && Array.isArray(x.historico) && Array.isArray(x.escopos) && x.escopos.every((e) => typeof e.liberado === 'boolean' && CHAVES.every((a) => e.areas?.[a])) ? x : null;
}
function lerDocumento(v: unknown): Documento | null {
  const x = v as Documento | null;
  return x && typeof x.texto === 'string' && typeof x.documento === 'string' && typeof x.regra === 'string' && (x.campanha === null || typeof x.campanha === 'string') ? x : null;
}

export function PainelAprovacoes({ api, vinculo }: { api: RetailApi; vinculo: Vinculo }) {
  const q = useConsulta(api, '/v1/approvals', 'gestor', lerEstado, useCallback(() => 10000, []));
  const [lendo, setLendo] = useState<Area | null>(null);
  const minha = vinculo.papel === 'aprovador' ? vinculo.area : null;
  return (
    <section className="panel" aria-labelledby="apr-title">
      <h2 id="apr-title">Aprovações</h2>
      <p className="hint">Cada decisão é de uma pessoa e vale para a versão exata do documento, da regra de fusão e da campanha de calibração. Nenhum programa aprova.</p>
      {q.erro && <p role="alert"><span aria-hidden="true">⚠</span> {q.erro}.</p>}
      {q.dados?.escopos.map((e) => (
        <div key={e.escopo} className="ac-escopo" data-testid={`escopo-${e.escopo}`}>
          <h3>
            {ESCOPOS[e.escopo]}{' '}
            {e.liberado
              ? <span className="badge badge-done"><span aria-hidden="true">✔</span> Liberado</span>
              : <span className="badge badge-error"><span aria-hidden="true">⛔</span> Bloqueado</span>}
          </h3>
          {e.escopo === 'loja' ? <p>O uso em loja ainda não tem contrato aprovado.</p> : (
            <>
              <ul className="cart-items">
                {CHAVES.map((a) => (
                  <li key={a}>
                    <span>
                      <strong>{AREAS[a]}</strong>: {e.areas[a].situacao}
                      {e.areas[a].decisao && `. ${quem(e.areas[a].decisao!)}, ${data(e.areas[a].decisao!.em)}, vale até ${data(e.areas[a].decisao!.vence)}`}
                    </span>
                    {e.areas[a].documento && (
                      <button type="button" className="linklike" aria-expanded={lendo === a} aria-label={`${lendo === a ? 'Fechar' : 'Ler'} documento de ${AREAS[a]}`} onClick={() => setLendo(lendo === a ? null : a)}>
                        {lendo === a ? 'Fechar' : 'Ler documento'}
                      </button>
                    )}
                  </li>
                ))}
              </ul>
              {e.mesma_pessoa && <p><span className="badge badge-warn"><span aria-hidden="true">!</span> Atenção</span> A mesma pessoa aprovou mais de uma área.</p>}
              {!e.liberado && e.motivos.some((m) => m.startsWith('campanha')) && <p>Também falta: {e.motivos.filter((m) => m.startsWith('campanha')).join(', ')}.</p>}
              {lendo && <Leitura key={lendo} api={api} area={lendo} decide={minha === lendo} aoGravar={q.recarregar} />}
            </>
          )}
        </div>
      ))}
      {!!q.dados?.historico.length && (
        <details>
          <summary>Histórico de decisões ({q.dados.historico.length})</summary>
          <div className="table-wrap">
            <table className="replay-table">
              <thead><tr><th scope="col">Data</th><th scope="col">Área</th><th scope="col">Decisão</th><th scope="col">Pessoa</th><th scope="col">Justificativa</th></tr></thead>
              <tbody>
                {q.dados.historico.map((h) => (
                  <tr key={h.id}><td>{data(h.em)}</td><td>{AREAS[h.area]}</td><td>{h.decisao === 'aprovar' ? 'Aprovada' : 'Recusada'}</td><td>{quem(h)}</td><td className="ac-livre">{h.justificativa}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}

function Leitura({ api, area, decide, aoGravar }: { api: RetailApi; area: Area; decide: boolean; aoGravar(): void }) {
  // Sem releitura automática: a decisão vale para o texto que está na tela. Se ele mudar, a API recusa.
  const q = useConsulta(api, `/v1/approvals/documents/bancada/${area}`, 'gestor', lerDocumento, useCallback(() => null, []));
  const comando = useComando(api, '/v1/approvals', 'gestor', useCallback(() => { aoGravar(); }, [aoGravar]));
  const [lido, setLido] = useState(false);
  const [justificativa, setJustificativa] = useState('');
  const [dias, setDias] = useState('30');
  const d = q.dados;
  const validade = /^\d{1,2}$/.test(dias) && Number(dias) >= 1 && Number(dias) <= 90 ? Number(dias) : null;
  const pronto = d && lido && justificativa.trim().length >= 10 && validade !== null && comando.situacao === 'livre';
  const decidir = (decisao: 'aprovar' | 'recusar') =>
    d && void comando.enviar(area, {
      id: `d-${crypto.randomUUID()}`, escopo: 'bancada', area, decisao, justificativa: justificativa.trim(), validade_dias: validade, documento: d.documento, regra: d.regra,
    }, decisao === 'aprovar' ? 'Aprovação registrada.' : 'Recusa registrada.');
  if (!d) return <p role="status">{q.erro ? `Não foi possível ler o documento: ${q.erro}.` : 'Lendo o documento…'}</p>;
  return (
    <div>
      <pre className="command ac-doc" tabIndex={0} aria-label={`Documento de ${AREAS[area]}`}>{d.texto}</pre>
      <p className="hint hash">Versão do documento: <code>{d.documento.slice(0, 16)}</code>. Regra de fusão: <code>{d.regra.slice(0, 16)}</code>.</p>
      {d.campanha === null
        ? <p><span className="badge badge-warn"><span aria-hidden="true">!</span> Atenção</span> Não há campanha de calibração válida. Quando ela for criada, a decisão precisará ser refeita.</p>
        : <details><summary>Campanha de calibração</summary><pre className="command ac-doc" tabIndex={0} aria-label="Campanha de calibração">{d.campanha}</pre></details>}
      {decide ? (
        <form onSubmit={(e) => e.preventDefault()}>
          <label className="ac-lido"><input type="checkbox" checked={lido} onChange={(e) => setLido(e.currentTarget.checked)} /> Li esta versão do documento inteira.</label>
          <label className="field ac-justificativa">
            Justificativa, sem dados pessoais (mínimo de 10 caracteres)
            <textarea rows={3} maxLength={1000} value={justificativa} onChange={(e) => setJustificativa(e.currentTarget.value)} />
          </label>
          <label className="field">
            Validade em dias, até 90
            <input type="text" inputMode="numeric" maxLength={2} value={dias} onChange={(e) => setDias(e.currentTarget.value)} />
          </label>
          <div className="decisions">
            <button type="button" className="btn" disabled={!pronto} onClick={() => decidir('aprovar')}>Aprovar</button>
            <button type="button" className="btn" disabled={!pronto} onClick={() => decidir('recusar')}>Recusar</button>
          </div>
        </form>
      ) : <p className="hint">Só quem tem o vínculo de aprovador desta área pode decidir.</p>}
      <Retorno comando={comando} />
    </div>
  );
}
