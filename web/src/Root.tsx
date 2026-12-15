import { lazy, Suspense, useState } from 'react';
import App from './App';
import type { LoadResult } from './data';

// O código que escreve na API fica em chunk próprio e só carrega no modo conectado.
const ConnectedApp = lazy(() => import('./features/connected/ConnectedApp').then((m) => ({ default: m.ConnectedApp })));

type Modo = 'replay' | 'conectado';

export function Root({ data }: { data: LoadResult }) {
  const [modo, setModo] = useState<Modo>(() =>
    new URLSearchParams(location.search).get('modo') === 'conectado' ? 'conectado' : 'replay',
  );
  const trocar = (m: Modo) => {
    const url = new URL(location.href);
    if (m === 'conectado') url.searchParams.set('modo', m);
    else url.searchParams.delete('modo');
    history.replaceState(null, '', url);
    setModo(m);
  };
  return (
    <>
      <nav className="modes" aria-label="Modo de uso">
        <button type="button" className="chip" aria-pressed={modo === 'replay'} onClick={() => trocar('replay')}>Replay V01</button>
        <button type="button" className="chip" aria-pressed={modo === 'conectado'} onClick={() => trocar('conectado')}>Simulador conectado</button>
      </nav>
      {modo === 'conectado' && data.ok ? (
        <Suspense fallback={<p className="scene-fallback">Carregando simulador…</p>}>
          <ConnectedApp store={data.replay.loja} />
        </Suspense>
      ) : (
        <App data={data} />
      )}
    </>
  );
}
