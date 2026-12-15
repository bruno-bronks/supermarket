import type { Frame, Store } from '../replay/types';
import { frameIndexAt, lastMovement, visitTimeline } from '../replay/clock';
import { describeEvent, formatBRL, formatSeconds, nomeProduto } from '../replay/format';

interface Props {
  selection: string | null;
  frames: readonly Frame[];
  t: number;
  store: Store;
}

export function ShelfInspector({ selection, frames, t, store }: Props) {
  const frame = frames[frameIndexAt(frames, t)];
  return (
    <section className="panel inspector" aria-labelledby="inspector-title">
      <h2 id="inspector-title">Detalhe da seleção</h2>
      <Body selection={selection} frames={frames} t={t} store={store} frame={frame} />
    </section>
  );
}

function Body({ selection, frames, t, store, frame }: Props & { frame: Frame }) {
  if (!selection)
    return <p className="muted">Selecione uma gôndola (A, B, M) ou o cliente V01 na cena ou nos botões acima.</p>;

  if (selection === 'V01') {
    const itens = Object.entries(frame.estado.cart).filter(([, q]) => q > 0);
    const linha = visitTimeline(frames, t);
    return (
      <>
        <h3>Cliente V01</h3>
        <dl className="kv">
          <dt>Situação</dt>
          <dd>{frame.estado.closed ? '✔ Encerrada' : '● Em andamento'}</dd>
          <dt>Total</dt>
          <dd>{formatBRL(frame.estado.total_centavos)}</dd>
        </dl>
        <h4>Saldo por produto</h4>
        {itens.length ? (
          <ul>{itens.map(([sku, q]) => <li key={sku}>{nomeProduto(sku)}: {q}</li>)}</ul>
        ) : (
          <p className="muted">Nenhum item no carrinho</p>
        )}
        <h4>Linha temporal</h4>
        <ol className="timeline">
          {linha.map((e) => (
            <li key={e.id}>
              <time>{formatSeconds(e.t_ms)}</time> {describeEvent(e.kind, e.sku, e.movimento)}
            </li>
          ))}
        </ol>
      </>
    );
  }

  const g = store.gondolas.find((x) => x.id === selection);
  if (!g) return <p className="muted">Seleção desconhecida.</p>;

  if (!g.sku) {
    return (
      <>
        <h3>Zona {g.id} • Prateleira mista de teste</h3>
        <dl className="kv">
          <dt>Saldo</dt>
          <dd><span aria-hidden="true">◌</span> sem contagem</dd>
          <dt>Mínimo</dt>
          <dd>indefinido</dd>
        </dl>
        <p className="muted">Zona mista: estoque desconhecido por definição; nenhum alerta é gerado.</p>
      </>
    );
  }

  const saldo = frame.estoque[g.sku];
  const mov = lastMovement(frames, t, g.sku);
  const abaixo = saldo !== undefined && g.minimo !== null && saldo <= g.minimo;
  return (
    <>
      <h3>Zona {g.id} • {nomeProduto(g.sku)}</h3>
      <dl className="kv">
        <dt>SKU</dt>
        <dd><code>{g.sku}</code></dd>
        <dt>Saldo</dt>
        <dd className="big">{saldo ?? '—'}</dd>
        <dt>Mínimo</dt>
        <dd>{g.minimo ?? '—'}</dd>
        <dt>Último movimento</dt>
        <dd>
          {mov
            ? `${describeEvent('observar', g.sku, mov.movimento)} em ${formatSeconds(mov.t_ms)} (${mov.eventId})`
            : 'sem movimentação'}
        </dd>
      </dl>
      {abaixo && (
        <p className="badge badge-warn"><span aria-hidden="true">⚠</span> Ruptura: saldo no mínimo ou abaixo</p>
      )}
    </>
  );
}
