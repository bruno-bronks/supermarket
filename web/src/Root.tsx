import { lazy, Suspense, useState } from 'react';
import App from './App';
import type { LoadResult } from './data';

// O código que escreve na API fica em chunk próprio e só carrega no modo conectado.
const ConnectedApp = lazy(() => import('./features/connected/ConnectedApp').then((m) => ({ default: m.ConnectedApp })));

const RunsApp = lazy(() => import('./features/runs/RunsApp').then((m) => ({ default: m.RunsApp })));

const MODOS = { replay: 'Replay V01', conectado: 'Simulador conectado', clientes: 'Vários clientes' };
type Modo = keyof typeof MODOS;

export function Root({ data }: { data: LoadResult }) {
  const [modo, setModo] = useState<Modo>(() => {
    const m = new URLSearchParams(location.search).get('modo');
    return m === 'conectado' || m === 'clientes' ? m : 'replay';
  });
  const trocar = (m: Modo) => {
    const url = new URL(location.href);
    if (m === 'replay') url.searchParams.delete('modo');
    else url.searchParams.set('modo', m);
    if (m !== 'clientes') url.searchParams.delete('execucao');
    history.replaceState(null, '', url);
    setModo(m);
  };
  return (
    <>
      <nav className="modes" aria-label="Modo de uso">
        {(Object.keys(MODOS) as Modo[]).map((m) => (
          <button key={m} type="button" className="chip" aria-pressed={modo === m} onClick={() => trocar(m)}>{MODOS[m]}</button>
        ))}
      </nav>
      {modo !== 'replay' && data.ok ? (
        <Suspense fallback={<p className="scene-fallback">Carregando simulador…</p>}>
          {modo === 'conectado' ? <ConnectedApp store={data.replay.loja} /> : <RunsApp />}
        </Suspense>
      ) : (
        <App data={data} />
      )}
    </>
  );
}
