import type { Frame, Replay } from '../replay/types';
import { frameIndexAt } from '../replay/clock';
import { formatBRL, nomeProduto } from '../replay/format';

/** Resultado final do arquivo; oculto até o encerramento da visita (04-integracao). */
export function SummaryPanel({ frames, t, replay }: { frames: readonly Frame[]; t: number; replay: Replay }) {
  const frame = frames[frameIndexAt(frames, t)];
  if (!frame.estado.closed) return null;
  const itens = Object.entries(frame.estado.cart).filter(([, q]) => q > 0);
  const funil = replay.indicadores?.funil ?? [];
  const devolucoes = funil.reduce((s, r) => s + r.devolucoes, 0);
  return (
    <section className="panel summary" aria-labelledby="summary-title">
      <h2 id="summary-title">Resumo da compra simulada</h2>
      <ul>{itens.map(([sku, q]) => <li key={sku}>{nomeProduto(sku)} × {q}</li>)}</ul>
      <dl className="kv">
        <dt>Total</dt>
        <dd className="big">{formatBRL(frame.estado.total_centavos)}</dd>
        <dt>Devoluções</dt>
        <dd>{devolucoes}</dd>
      </dl>
      <p className="muted">
        <span aria-hidden="true">ℹ</span> Simulação sintética: nenhum pagamento foi solicitado ou processado.
        Indicadores vêm de replay.json (uma visita), separados da amostra de 20 visitas do demo.py.
      </p>
    </section>
  );
}
