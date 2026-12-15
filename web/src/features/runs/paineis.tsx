import { describeEvent, formatBRL, formatSeconds, nomeProduto } from '../../replay/format';
import type { Acompanhamento, Decisao, Pendencia } from './acompanhamento';
import type { Motivo, Registro } from './contrato';

const MOTIVO: Record<Motivo, string> = {
  divergencia: 'Câmera e balança discordam',
  sinal_unico: 'Só um sensor registrou',
  confianca: 'Confiança abaixo de 0,95',
  sem_saldo: 'Retirada com prateleira sem saldo',
};
const sensor = (v: string | null) => v ?? 'sem leitura';

export function Revisor({ x, onDecidir, onReenviar }: { x: Acompanhamento; onDecidir(d: Decisao): void; onReenviar(): void }) {
  const p: Pendencia | null = x.pendencia;
  const ocupado = x.revisao !== 'livre';
  return (
    <section className={`panel${p ? ' review' : ''}`} aria-labelledby="rev-title">
      <h2 id="rev-title">Revisor humano</h2>
      {!p ? (
        <p className="muted">Nenhuma pendência para decidir.</p>
      ) : (
        <>
          <p><span aria-hidden="true">⚠</span> <strong>{MOTIVO[p.motivo] ?? p.motivo}</strong>. A simulação está pausada.</p>
          <dl className="kv">
            <dt>Cliente</dt><dd><code>{p.sessao}</code></dd>
            <dt>Produto</dt><dd>{nomeProduto(p.sku)}</dd>
            <dt>Câmera</dt><dd>{sensor(p.camera)}</dd>
            <dt>Balança</dt><dd>{sensor(p.balanca)}</dd>
            <dt>Confiança</dt><dd>{p.confianca?.toLocaleString('pt-BR', { minimumFractionDigits: 2 }) ?? '—'}</dd>
            <dt>Na prateleira</dt><dd>{p.saldo}</dd>
            <dt>No carrinho</dt><dd>{p.noCarrinho}</dd>
          </dl>
          {x.revisao === 'sem_retorno' ? (
            <button type="button" className="btn btn-primary" onClick={onReenviar}>Reenviar a mesma decisão</button>
          ) : (
            <div className="decisions" role="group" aria-label="Decisão do revisor">
              <button type="button" className="btn" disabled={ocupado || p.saldo === 0} onClick={() => onDecidir('pegar')}>Confirmar retirada</button>
              <button type="button" className="btn" disabled={ocupado || p.noCarrinho === 0} onClick={() => onDecidir('devolver')}>Confirmar devolução</button>
              <button type="button" className="btn" disabled={ocupado} onClick={() => onDecidir('ignorar')}>Ignorar leitura</button>
            </div>
          )}
          {p.saldo === 0 && <p className="hint">Sem saldo, a retirada não pode ser confirmada. A conferência da prateleira chega na S4.</p>}
        </>
      )}
    </section>
  );
}

export function Visitas({ ultimos, selecao, onSelecionar }: {
  ultimos: ReadonlyMap<string, Registro>;
  selecao: string | null;
  onSelecionar(id: string | null): void;
}) {
  return (
    <section className="panel" aria-labelledby="vis-title">
      <h2 id="vis-title">Visitas no instante da cena</h2>
      {!ultimos.size ? (
        <p className="muted">Nenhum cliente entrou ainda.</p>
      ) : (
        <div className="table-wrap scroll" tabIndex={0} role="region" aria-labelledby="vis-title">
          <table className="replay-table">
            <thead>
              <tr><th scope="col">Cliente</th><th scope="col">Situação</th><th scope="col">Carrinho</th><th scope="col">Total</th></tr>
            </thead>
            <tbody>
              {[...ultimos].map(([id, { estado }]) => (
                <tr key={id} className={selecao === id ? 'current' : ''}>
                  <th scope="row">
                    <button type="button" className="linklike" aria-pressed={selecao === id} onClick={() => onSelecionar(selecao === id ? null : id)}>{id}</button>
                  </th>
                  <td>{estado.closed ? '✔ Encerrada' : estado.pending ? '⚠ Em revisão' : '● Na loja'}</td>
                  <td>{Object.entries(estado.cart).filter(([, q]) => q > 0).map(([k, q]) => `${nomeProduto(k)} ${q}`).join(', ') || 'vazio'}</td>
                  <td>{formatBRL(estado.total_centavos)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

const REVISAO = { pegar: 'retirada confirmada', devolver: 'devolução confirmada', ignorar: 'leitura ignorada' };

function descrever({ evento: e, estado }: Registro): string {
  if (e.kind === 'revisar') return `Revisão: ${REVISAO[e.decisao!]}`;
  // Pendente não é movimento: nada foi pego nem devolvido até a revisão.
  if (estado.pending) return `Em revisão: ${nomeProduto(e.sku).toLowerCase()} • ${MOTIVO[estado.pending.motivo as Motivo]}`;
  return describeEvent(e.kind, e.sku ?? null, e.camera ?? null);
}

const LINHAS = 50;

export function Registros({ registros, instantes }: { registros: readonly Registro[]; instantes: readonly number[] }) {
  const inicio = Math.max(0, registros.length - LINHAS);
  return (
    <section className="panel" aria-labelledby="reg-title">
      <h2 id="reg-title">
        Registros recebidos da API{' '}
        <span className="muted">({registros.length > LINHAS ? `últimos ${LINHAS} de ${registros.length}` : registros.length})</span>
      </h2>
      {!!registros.length && (
        <div className="table-wrap scroll" tabIndex={0} role="region" aria-labelledby="reg-title">
          <table className="replay-table">
            <thead>
              <tr><th scope="col">Nº</th><th scope="col">Instante</th><th scope="col">Cliente</th><th scope="col">Perfil</th><th scope="col">Ação</th></tr>
            </thead>
            <tbody>
              {registros.slice(inicio).map((r, i) => (
                <tr key={r.cursor}>
                  <td>{r.cursor}</td>
                  <td>{formatSeconds(instantes[inicio + i])}</td>
                  <td>{r.evento.session}</td>
                  <td>{r.perfil}</td>
                  <td>{descrever(r)}</td>
                </tr>
              )).reverse()}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
