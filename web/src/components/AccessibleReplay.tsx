import type { Frame, Inventory } from '../replay/types';
import { frameIndexAt } from '../replay/clock';
import { describeEvent, formatBRL, formatSeconds, nomeProduto } from '../replay/format';

const inv = (i: Inventory, hideZero = false) =>
  Object.entries(i)
    .filter(([, q]) => !hideZero || q > 0)
    .map(([k, q]) => `${nomeProduto(k)} ${q}`)
    .join(', ') || '—';

/** Alternativa textual completa da reprodução; também é a vista quando WebGL falha. */
export function AccessibleReplay({
  frames,
  t,
  onSeek,
}: {
  frames: readonly Frame[];
  t: number;
  onSeek(t: number): void;
}) {
  const cur = frameIndexAt(frames, t);
  return (
    <div className="table-wrap">
      <table className="replay-table">
        <caption>Quadros da visita V01 (dados do arquivo replay.json)</caption>
        <thead>
          <tr>
            <th scope="col">Tempo</th>
            <th scope="col">Posição X,Z (m)</th>
            <th scope="col">Zona</th>
            <th scope="col">Evento</th>
            <th scope="col">Carrinho</th>
            <th scope="col">Total</th>
            <th scope="col">Estoque</th>
          </tr>
        </thead>
        <tbody>
          {frames.map((f, i) => {
            const ev = f.evento;
            const mov = ev?.kind === 'observar' ? (ev.camera === ev.balanca ? ev.camera : 'conflito') : null;
            return (
              <tr key={f.t_ms} aria-current={i === cur ? 'true' : undefined} className={i === cur ? 'current' : ''}>
                <th scope="row">
                  <button type="button" className="linklike" onClick={() => onSeek(f.t_ms)}>
                    {formatSeconds(f.t_ms)}
                  </button>
                </th>
                <td>{f.xz.join(', ')}</td>
                <td>{f.zona ?? '—'}</td>
                <td>{ev ? `${ev.id} • ${describeEvent(ev.kind, ev.sku ?? null, mov ?? null)}` : '—'}</td>
                <td>{inv(f.estado.cart, true)}</td>
                <td>{formatBRL(f.estado.total_centavos)}</td>
                <td>{inv(f.estoque)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
