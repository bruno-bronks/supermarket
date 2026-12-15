import { useCallback, useState } from 'react';
import type { RetailApi } from '../../services/retailApi';
import type { Pendencia } from '../runs/acompanhamento';
import { BotoesDecisao, Evidencia, MOTIVO } from '../runs/Decisao';
import type { Motivo } from '../runs/contrato';
import { hora, Leitura, Retorno, rotaDe } from './comum';
import { lerFila, type ItemFila } from './contrato';
import { useComando, useConsulta } from './useApi';

const paraPendencia = ({ no_carrinho, ...p }: ItemFila): Pendencia => ({ ...p, noCarrinho: no_carrinho });

export function PainelFila({ api, runId }: { api: RetailApi; runId: string }) {
  const q = useConsulta(api, `${rotaDe(runId)}/queue`, 'revisor', lerFila, useCallback(() => 2000, []));
  const comando = useComando(api, `${rotaDe(runId)}/events`, 'revisor', q.recarregar);
  const [motivo, setMotivo] = useState<Motivo | ''>('');
  const [zona, setZona] = useState('');
  const todas = q.dados?.pendencias ?? [];
  const visiveis = todas.filter((p) => (!motivo || p.motivo === motivo) && (!zona || p.zona === zona));

  return (
    <section className="panel" aria-labelledby="fila-title">
      <h2 id="fila-title">Fila de revisão {q.dados && <span className="muted">({todas.length} em aberto)</span>}</h2>
      <Leitura lidaEm={q.dados?.lida_em ?? null} erro={q.erro} />
      <div className="playback-row">
        <label className="field">
          Motivo
          <select value={motivo} onChange={(e) => setMotivo(e.currentTarget.value as Motivo | '')}>
            <option value="">Todos</option>
            {(Object.keys(MOTIVO) as Motivo[]).map((m) => (
              <option key={m} value={m}>{MOTIVO[m]} ({todas.filter((p) => p.motivo === m).length})</option>
            ))}
          </select>
        </label>
        <label className="field">
          Zona
          <select value={zona} onChange={(e) => setZona(e.currentTarget.value)}>
            <option value="">Todas</option><option>A</option><option>B</option>
          </select>
        </label>
      </div>
      <Retorno comando={comando} />
      {q.dados && !visiveis.length && <p>{todas.length ? 'Nenhuma pendência com este filtro.' : 'Nenhuma pendência em aberto.'}</p>}
      <ol className="ops-cards">
        {visiveis.map((item) => {
          const p = paraPendencia(item);
          const id = `${p.sessao}-${p.seq + 1}`;
          return (
            <li key={id} className="panel review" data-testid={`pendencia-${p.sessao}`}>
              <h3><span aria-hidden="true">⚠</span> {MOTIVO[p.motivo] ?? p.motivo}</h3>
              <p className="hint">Zona {item.zona} • na fila desde {hora(item.aberta_em)}</p>
              <Evidencia p={p} />
              <BotoesDecisao
                p={p} bloqueado={!!q.erro || comando.situacao !== 'livre'}
                onDecidir={(decisao, justificativa) =>
                  void comando.enviar(id, { evento: { id, session: p.sessao, seq: p.seq + 1, kind: 'revisar', decisao }, justificativa }, `Decisão gravada para ${p.sessao}.`)
                }
              />
            </li>
          );
        })}
      </ol>
    </section>
  );
}
