import type { Frame } from '../replay/types';
import { formatBRL, nomeProduto } from '../replay/format';

/** Carrinho da visita como gravado no quadro. Não recalcula preço. */
export function VisitCart({ frame, visita = 'V01' }: { frame: Pick<Frame, 'estado'>; visita?: string }) {
  const { estado } = frame;
  const itens = Object.entries(estado.cart).filter(([, q]) => q > 0);
  return (
    <section className="panel cart" aria-labelledby="cart-title">
      <h2 id="cart-title">Carrinho {visita}</h2>
      <p className="cart-status" data-testid="cart-status">
        {estado.closed ? (
          <span className="badge badge-done"><span aria-hidden="true">✔</span> Visita Encerrada</span>
        ) : (
          <span className="badge badge-open"><span aria-hidden="true">●</span> Visita Aberta</span>
        )}
        {estado.pending && (
          <span className="badge badge-warn"><span aria-hidden="true">⚠</span> Pendência em revisão</span>
        )}
      </p>
      {itens.length === 0 ? (
        <p className="muted">Carrinho vazio</p>
      ) : (
        <ul className="cart-items">
          {itens.map(([sku, q]) => (
            <li key={sku}>
              <span>{nomeProduto(sku)}</span> <span className="qty">{q}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="cart-total">
        <span>Total</span>{' '}
        <strong data-testid="cart-total">{formatBRL(estado.total_centavos)}</strong>
      </p>
    </section>
  );
}
