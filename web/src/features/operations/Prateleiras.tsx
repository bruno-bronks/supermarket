import { useCallback, useState } from 'react';
import { nomeProduto } from '../../replay/format';
import type { RetailApi } from '../../services/retailApi';
import { hora, Leitura, Retorno, rotaDe } from './comum';
import { lerPrateleiras, type Prateleiras, type ZonaPrateleira } from './contrato';
import { useComando, useConsulta, type Comando } from './useApi';

const novoId = () => `t-${crypto.randomUUID().slice(0, 13)}`;
const unidades = (v: string) => (/^\d{1,3}$/.test(v) ? Number(v) : null);
const comSinal = (n: number) => (n > 0 ? `+${n}` : String(n));

export function PainelPrateleiras({ api, runId }: { api: RetailApi; runId: string }) {
  const q = useConsulta(api, `${rotaDe(runId)}/shelf`, 'repositor', lerPrateleiras, useCallback(() => 2000, []));
  const comando = useComando(api, `${rotaDe(runId)}/shelf`, 'repositor', q.recarregar);
  const d = q.dados;
  return (
    <section className="panel" aria-labelledby="prat-title">
      <h2 id="prat-title">Prateleiras</h2>
      <Leitura lidaEm={d?.lida_em ?? null} erro={q.erro} />
      {d?.situacao === 'encerrada' && <p>Execução encerrada. As prateleiras não aceitam mais tarefas.</p>}
      <Retorno comando={comando} />
      <ul className="ops-cards">
        {d?.zonas.map((z) => (
          <Zona key={z.zona} z={z} leitura={d} comando={comando} bloqueado={!!q.erro || comando.situacao !== 'livre' || d.situacao !== 'aberta'} />
        ))}
      </ul>
    </section>
  );
}

function Zona({ z, leitura, comando, bloqueado }: { z: ZonaPrateleira; leitura: Prateleiras; comando: Comando; bloqueado: boolean }) {
  if (z.sku === null)
    return (
      <li className="panel"><h3>{z.zona} • Mista</h3><p>Sem contagem.</p></li>
    );
  const baixa = z.saldo! < z.minimo!;
  return (
    <li className={`panel${z.sugerida ? ' review' : ''}`} data-testid={`zona-${z.zona}`}>
      <h3>{z.zona} • {nomeProduto(z.sku)}</h3>
      <p>
        {baixa && <span className="badge badge-warn"><span aria-hidden="true">▼</span> Abaixo do mínimo</span>}
        {z.contagem === 'incerta' && <span className="badge badge-warn"><span aria-hidden="true">?</span> Contagem incerta</span>}
        {!z.sugerida && <span className="badge badge-done"><span aria-hidden="true">✔</span> Em ordem</span>}
      </p>
      <dl className="kv">
        <dt>Saldo no sistema</dt><dd className="big" data-testid={`ops-saldo-${z.zona}`}>{z.saldo}</dd>
        <dt>Mínimo</dt><dd>{z.minimo}</dd>
        <dt>Repostos</dt><dd>{z.repostos}</dd>
        <dt>Ajustes</dt><dd>{comSinal(z.ajustes ?? 0)}</dd>
        <dt>Última contagem</dt>
        <dd>{z.ultima_contagem ? `${z.ultima_contagem.contado} às ${hora(z.ultima_contagem.em)}, mais ${z.ultima_contagem.reposto} repostos` : 'nenhuma'}</dd>
      </dl>
      {z.tarefa ? (
        <Contagem key={z.tarefa.id} z={z} tarefa={z.tarefa} leitura={leitura} comando={comando} bloqueado={bloqueado} />
      ) : (
        <button
          type="button" className={`btn${z.sugerida ? ' btn-primary' : ''}`} disabled={bloqueado}
          onClick={() => void comando.enviar(z.zona, { id: novoId(), tipo: 'reservar', zona: z.zona }, `Zona ${z.zona} reservada. Conte antes de repor.`)}
        >
          Reservar tarefa
        </button>
      )}
    </li>
  );
}

function Contagem({ z, tarefa, leitura, comando, bloqueado }: {
  z: ZonaPrateleira;
  tarefa: { id: string; reservada_em: string };
  leitura: Prateleiras;
  comando: Comando;
  bloqueado: boolean;
}) {
  // A contagem vale para o registro mais recente conhecido quando foi digitada, não para o do envio.
  const [contagem, setContagem] = useState<{ texto: string; base: number; em: string } | null>(null);
  const [reposto, setReposto] = useState('0');
  const contado = unidades(contagem?.texto ?? '');
  const extra = unidades(reposto);
  const pronto = contagem && contado !== null && extra !== null;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (pronto && !bloqueado)
          void comando.enviar(z.zona, { id: novoId(), tipo: 'confirmar', tarefa: tarefa.id, contado, reposto: extra, base: contagem.base }, `Zona ${z.zona}: contagem e reposição gravadas.`);
      }}
    >
      <p className="hint">Tarefa reservada às {hora(tarefa.reservada_em)}. O saldo só muda ao confirmar.</p>
      <div className="playback-row">
        <label className="field">
          Contado antes de repor
          <input
            type="text" inputMode="numeric" maxLength={3} value={contagem?.texto ?? ''} disabled={bloqueado}
            onChange={(e) => setContagem(e.currentTarget.value ? { texto: e.currentTarget.value, base: leitura.cursor, em: leitura.lida_em } : null)}
          />
        </label>
        <label className="field">
          Unidades repostas
          <input type="text" inputMode="numeric" maxLength={3} value={reposto} disabled={bloqueado} onChange={(e) => setReposto(e.currentTarget.value)} />
        </label>
      </div>
      {contagem && contado !== null && (
        <p className="hint">Contagem referente ao registro {contagem.base}, das {hora(contagem.em)}. Movimentos posteriores serão descontados pela API.</p>
      )}
      {((contagem && contado === null) || extra === null) && <p role="alert">Use números inteiros de 0 a 999.</p>}
      <div className="decisions">
        <button type="submit" className="btn btn-primary" disabled={bloqueado || !pronto}>Confirmar contagem e reposição</button>
        <button type="button" className="btn" disabled={bloqueado} onClick={() => void comando.enviar(z.zona, { id: novoId(), tipo: 'liberar', tarefa: tarefa.id }, `Zona ${z.zona} liberada sem alteração.`)}>
          Liberar tarefa
        </button>
      </div>
    </form>
  );
}
