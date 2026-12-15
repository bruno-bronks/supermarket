import { Component, lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Replay } from './replay/types';
import type { LoadResult } from './data';
import { frameIndexAt, nextEventTime, prevEventTime } from './replay/clock';
import { describeEvent, formatBRL, formatClock, formatSeconds } from './replay/format';
import { usePlayback } from './replay/usePlayback';
import { PlaybackBar } from './components/PlaybackBar';
import { VisitCart } from './components/VisitCart';
import { ShelfInspector } from './components/ShelfInspector';
import { EventLog } from './components/EventLog';
import { AccessibleReplay } from './components/AccessibleReplay';
import { SummaryPanel } from './components/SummaryPanel';

// Three.js fica em chunk separado: a tabela funciona mesmo se a cena não carregar.
const StoreScene = lazy(() => import('./scene/StoreScene').then((m) => ({ default: m.StoreScene })));

class SceneBoundary extends Component<{ onError(msg: string): void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(err: unknown) {
    this.props.onError(err instanceof Error ? err.message : String(err));
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

const SELECTABLE = [
  { id: 'A', label: 'A • Café' },
  { id: 'B', label: 'B • Arroz' },
  { id: 'M', label: 'M • Mista' },
  { id: 'V01', label: 'Cliente V01' },
];

function prefersReducedMotion() {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
}

export default function App({ data }: { data: LoadResult }) {
  if (!data.ok) {
    const e = data.error;
    return (
      <div className="app">
        <TopBar storeId="—" clock="—" total={null} />
        <main id="main" className="error-page">
          <section className="panel error" role="alert">
            <h1><span aria-hidden="true">⛔</span> Reprodução interrompida</h1>
            <dl className="kv">
              <dt>Arquivo</dt><dd><code>{e.arquivo}</code></dd>
              <dt>Índice</dt><dd>{e.indice ?? '—'}</dd>
              <dt>Motivo</dt><dd>{e.motivo}</dd>
            </dl>
          </section>
        </main>
      </div>
    );
  }
  return <Player replay={data.replay} />;
}

function Player({ replay }: { replay: Replay }) {
  const { frames, loja } = replay;
  const end = frames[frames.length - 1].t_ms;
  const pb = usePlayback(end);
  const idx = frameIndexAt(frames, pb.t);
  const frame = frames[idx];

  const [selection, setSelection] = useState<string | null>(null);
  const [view, setView] = useState<'orbita' | 'superior'>('orbita');
  const [focusToken, setFocusToken] = useState(0);
  const [resetToken, setResetToken] = useState(0);
  const [reducedMotion, setReducedMotion] = useState(prefersReducedMotion);
  const forcedNoWebGL = useMemo(() => new URLSearchParams(location.search).get('webgl') === '0', []);
  const [webglError, setWebglError] = useState<string | null>(
    forcedNoWebGL ? 'WebGL desativado pelo parâmetro ?webgl=0' : null,
  );
  const [showTable, setShowTable] = useState(false);
  const [announce, setAnnounce] = useState('');

  // Anuncia apenas transições relevantes (eventos) na região acessível.
  const lastAnnounced = useRef<string | null>(frames[0].evento?.id ?? null);
  const lastEventIdx = useMemo(() => {
    for (let i = idx; i >= 0; i--) if (frames[i].evento) return i;
    return 0;
  }, [frames, idx]);
  useEffect(() => {
    const f = frames[lastEventIdx];
    const ev = f.evento!;
    if (ev.id === lastAnnounced.current) return;
    lastAnnounced.current = ev.id;
    const mov = ev.kind === 'observar' ? (ev.camera === ev.balanca ? ev.camera : 'conflito') : null;
    setAnnounce(
      `${formatSeconds(f.t_ms)}: ${ev.session} • ${describeEvent(ev.kind, ev.sku ?? null, mov ?? null)} • total ${formatBRL(f.estado.total_centavos)}`,
    );
  }, [frames, lastEventIdx]);
  useEffect(() => {
    if (pb.hiddenPause) setAnnounce('Reprodução pausada porque a aba ficou oculta.');
  }, [pb.hiddenPause]);

  const prevT = prevEventTime(frames, pb.t);
  const nextT = nextEventTime(frames, pb.t);
  const goPrev = () => prevT !== null && (pb.pause(), pb.seek(prevT));
  const goNext = () => nextT !== null && (pb.pause(), pb.seek(nextT));

  const restart = () => {
    pb.restart();
    setSelection(null);
    setView('orbita');
    setResetToken((n) => n + 1);
    lastAnnounced.current = frames[0].evento?.id ?? null;
    setAnnounce('Reprodução reiniciada.');
  };

  // Atalhos de teclado, sem capturar campos e botões.
  const keys = useRef({ toggle: pb.toggle, goPrev, goNext });
  keys.current = { toggle: pb.toggle, goPrev, goNext };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      const el = e.target as HTMLElement;
      const tag = el.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable) return;
      if (e.key === ' ' && tag !== 'BUTTON' && tag !== 'SUMMARY' && tag !== 'A') {
        e.preventDefault();
        keys.current.toggle();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        keys.current.goPrev();
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        keys.current.goNext();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const tableVisible = showTable || !!webglError;

  return (
    <div className="app">
      <a className="skip" href="#controles">Ir para os controles</a>
      <TopBar storeId={loja.id} clock={formatClock(pb.t)} total={frame.estado.total_centavos} />
      <main id="main" className="layout">
        <section className="scene-area" aria-label="Cena 3D">
          <div className="scene-toolbar" role="toolbar" aria-label="Seleção e câmera">
            <div className="group">
              {SELECTABLE.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className="chip"
                  aria-pressed={selection === s.id}
                  onClick={() => setSelection(selection === s.id ? null : s.id)}
                >
                  {s.label}
                </button>
              ))}
            </div>
            <div className="group">
              <button type="button" className="chip" aria-pressed={view === 'superior'} onClick={() => setView(view === 'superior' ? 'orbita' : 'superior')} disabled={!!webglError}>
                Vista superior
              </button>
              <button type="button" className="chip" onClick={() => setFocusToken((n) => n + 1)} disabled={!selection || !!webglError}>
                Focar seleção
              </button>
              <button type="button" className="chip" onClick={() => { setView('orbita'); setResetToken((n) => n + 1); }} disabled={!!webglError}>
                Visão geral
              </button>
              <label className="chip">
                <input type="checkbox" checked={reducedMotion} onChange={(e) => setReducedMotion(e.currentTarget.checked)} /> Reduzir movimento
              </label>
            </div>
          </div>
          <div className="scene-box">
            {webglError ? (
              <div className="scene-fallback" role="status">
                <p><span aria-hidden="true">⚠</span> Cena 3D indisponível: {webglError}.</p>
                <p>A reprodução continua na tabela de quadros abaixo.</p>
              </div>
            ) : (
              <SceneBoundary onError={setWebglError}>
                <Suspense fallback={<p className="scene-fallback">Carregando cena 3D…</p>}>
                  <StoreScene
                    store={loja}
                    frames={frames}
                    t={pb.t}
                    estoque={frame.estoque}
                    cart={frame.estado.cart}
                    selection={selection}
                    onSelect={setSelection}
                    view={view}
                    focusToken={focusToken}
                    resetToken={resetToken}
                    reducedMotion={reducedMotion}
                    onWebGLError={setWebglError}
                  />
                </Suspense>
              </SceneBoundary>
            )}
            {pb.hiddenPause && (
              <p className="notice" role="status"><span aria-hidden="true">⏸</span> Pausado: a aba ficou oculta. Use Reproduzir para retomar.</p>
            )}
          </div>
        </section>

        <div id="controles" className="controls-area">
          <PlaybackBar
            frames={frames}
            t={pb.t}
            playing={pb.playing}
            speed={pb.speed}
            end={end}
            onToggle={pb.toggle}
            onRestart={restart}
            onSpeed={pb.setSpeed}
            onSeek={pb.seek}
            onPrevEvent={goPrev}
            onNextEvent={goNext}
            canPrev={prevT !== null}
            canNext={nextT !== null}
          />
        </div>

        <aside className="side-area" aria-label="Resumo e detalhe">
          <VisitCart frame={frame} />
          <SummaryPanel frames={frames} t={pb.t} replay={replay} />
          <ShelfInspector selection={selection} frames={frames} t={pb.t} store={loja} />
        </aside>

        <div className="events-area">
          <EventLog frames={frames} t={pb.t} onSeek={(ms) => { pb.pause(); pb.seek(ms); }} />
        </div>

        <section className="table-area panel" aria-labelledby="table-title">
          <div className="table-head">
            <h2 id="table-title">Reprodução em tabela</h2>
            {!webglError && (
              <button type="button" className="btn" aria-expanded={tableVisible} aria-controls="replay-table" onClick={() => setShowTable((v) => !v)}>
                {tableVisible ? 'Ocultar tabela' : 'Mostrar tabela'}
              </button>
            )}
          </div>
          <div id="replay-table" hidden={!tableVisible}>
            <AccessibleReplay frames={frames} t={pb.t} onSeek={(ms) => { pb.pause(); pb.seek(ms); }} />
          </div>
        </section>
      </main>
      <div className="sr-only" aria-live="polite" aria-atomic="true">{announce}</div>
    </div>
  );
}

function TopBar({ storeId, clock, total }: { storeId: string; clock: string; total: number | null }) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="logo" aria-hidden="true">◆</span> Bronk’s IA <span className="product">RetailSense</span>
      </div>
      <dl className="topbar-meta">
        <div><dt>Loja</dt><dd>{storeId}</dd></div>
        <div><dt>Modo</dt><dd><span className="mode"><span aria-hidden="true">▶</span> Replay • somente leitura</span></dd></div>
        <div><dt>Relógio</dt><dd><time className="clock">{clock}</time></dd></div>
        {total !== null && <div><dt>Total V01</dt><dd className="topbar-total">{formatBRL(total)}</dd></div>}
      </dl>
    </header>
  );
}
