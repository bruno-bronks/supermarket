import { formatBRL } from '../replay/format';

interface Props {
  storeId: string;
  clock: string;
  total: number | null;
  modo?: 'replay' | 'conectado';
  visita?: string;
}

export function TopBar({ storeId, clock, total, modo = 'replay', visita = 'V01' }: Props) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="logo" aria-hidden="true">◆</span> Bronk’s IA <span className="product">RetailSense</span>
      </div>
      <dl className="topbar-meta">
        <div><dt>Loja</dt><dd>{storeId}</dd></div>
        <div>
          <dt>Modo</dt>
          <dd>
            <span className="mode">
              {modo === 'replay' ? <><span aria-hidden="true">▶</span> Replay • somente leitura</> : <><span aria-hidden="true">⇄</span> Conectado • grava na API local</>}
            </span>
          </dd>
        </div>
        <div><dt>Relógio</dt><dd><time className="clock">{clock}</time></dd></div>
        {total !== null && <div><dt>Total {visita}</dt><dd className="topbar-total">{formatBRL(total)}</dd></div>}
      </dl>
    </header>
  );
}
