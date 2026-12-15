import type { Frame } from '../replay/types';
import { SPEEDS, type Speed } from '../replay/playback';
import { formatClock } from '../replay/format';

interface Props {
  frames: readonly Frame[];
  t: number;
  playing: boolean;
  speed: Speed;
  end: number;
  onToggle(): void;
  onRestart(): void;
  onSpeed(s: Speed): void;
  onSeek(t: number): void;
  onPrevEvent(): void;
  onNextEvent(): void;
  canPrev: boolean;
  canNext: boolean;
}

export function PlaybackBar(p: Props) {
  const fmtSpeed = (s: number) => `${s.toLocaleString('pt-BR')}×`;
  return (
    <section className="panel playback" aria-label="Controles de reprodução">
      <div className="playback-row">
        <button type="button" className="btn btn-primary" onClick={p.onToggle} aria-keyshortcuts="Space">
          <span aria-hidden="true">{p.playing ? '❚❚' : '▶'}</span> {p.playing ? 'Pausar' : p.t >= p.end ? 'Reproduzir de novo' : 'Reproduzir'}
        </button>
        <button type="button" className="btn" onClick={p.onPrevEvent} disabled={!p.canPrev} aria-keyshortcuts="ArrowLeft">
          <span aria-hidden="true">⏮</span> Evento anterior
        </button>
        <button type="button" className="btn" onClick={p.onNextEvent} disabled={!p.canNext} aria-keyshortcuts="ArrowRight">
          Próximo evento <span aria-hidden="true">⏭</span>
        </button>
        <button type="button" className="btn" onClick={p.onRestart}>
          <span aria-hidden="true">↺</span> Reiniciar
        </button>
        <fieldset className="speeds">
          <legend>Velocidade</legend>
          {SPEEDS.map((s) => (
            <label key={s} className={s === p.speed ? 'chip chip-on' : 'chip'}>
              <input type="radio" name="speed" value={s} checked={s === p.speed} onChange={() => p.onSpeed(s)} />
              {fmtSpeed(s)}
            </label>
          ))}
        </fieldset>
      </div>
      <div className="timeline-row">
        <label htmlFor="timeline" className="sr-only">Linha do tempo</label>
        <output className="clock-small" htmlFor="timeline">{formatClock(p.t)}</output>
        <div className="track">
          <input
            id="timeline"
            type="range"
            min={0}
            max={p.end}
            step={100}
            value={Math.round(p.t)}
            aria-valuetext={`${formatClock(p.t)} de ${formatClock(p.end)}`}
            onChange={(e) => p.onSeek(Number(e.currentTarget.value))}
          />
          <div className="ticks" aria-hidden="true">
            {p.frames.filter((f) => f.evento).map((f) => (
              <span key={f.t_ms} className="tick" style={{ left: `${(f.t_ms / p.end) * 100}%` }} />
            ))}
          </div>
        </div>
        <span className="clock-small">{formatClock(p.end)}</span>
      </div>
      <p className="hint">Atalhos: Espaço reproduz/pausa • ← → navegam por evento</p>
    </section>
  );
}
