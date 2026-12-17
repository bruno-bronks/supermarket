import { formatBRL } from '../replay/format';

const MODOS = {
  replay: { icone: '▶', texto: 'Replay • somente leitura' },
  conectado: { icone: '⇄', texto: 'Conectado • grava na API local' },
  clientes: { icone: '◉', texto: 'Vários clientes • acompanha e revisa' },
  operacoes: { icone: '▦', texto: 'Operações • fila, prateleiras e análise' },
  acesso: { icone: '⚿', texto: 'Acesso • pessoas e aprovações' },
};

interface Props {
  storeId: string;
  clock: string;
  total: number | null;
  modo?: keyof typeof MODOS;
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
              <span aria-hidden="true">{MODOS[modo].icone}</span> {MODOS[modo].texto}
            </span>
          </dd>
        </div>
        <div><dt>Relógio</dt><dd><time className="clock">{clock}</time></dd></div>
        {total !== null && <div><dt>Total {visita}</dt><dd className="topbar-total">{formatBRL(total)}</dd></div>}
      </dl>
    </header>
  );
}
