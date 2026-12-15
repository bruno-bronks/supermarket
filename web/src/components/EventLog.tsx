import type { Frame } from '../replay/types';
import { visitTimeline } from '../replay/clock';
import { describeEvent, formatBRL, formatSeconds } from '../replay/format';

export function EventLog({ frames, t, onSeek }: { frames: readonly Frame[]; t: number; onSeek(t: number): void }) {
  const linha = visitTimeline(frames, t);
  const total = frames.filter((f) => f.evento).length;
  return (
    <section className="panel events" aria-labelledby="events-title">
      <h2 id="events-title">
        Eventos <span className="muted">({linha.length} de {total})</span>
      </h2>
      <ol className="event-list">
        {linha.map((e, i) => (
          <li key={e.id} className={i === linha.length - 1 ? 'latest' : ''}>
            <button type="button" className="linklike" onClick={() => onSeek(e.t_ms)}>
              <time>{formatSeconds(e.t_ms)}</time>
            </button>{' '}
            <code>{e.id}</code> {describeEvent(e.kind, e.sku, e.movimento)}
            <span className="muted"> • total {formatBRL(e.total_centavos)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
