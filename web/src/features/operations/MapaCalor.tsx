// Planta 2D com permanência por célula. Uma cor só, do escuro (pouco) ao claro (muito), em faixas iguais.
import { useState } from 'react';
import lojaRaw from '../../../../examples/loja.json';
import type { Mapa } from './contrato';

const RAMPA = ['#0e3d7e', '#1757ac', '#2370cd', '#338ced', '#6aabf1', '#9dc8f7', '#cce3fd'];
const num = (v: number, casas = 1) => v.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });

export const faixaDe = (v: number, maximo: number) => Math.min(RAMPA.length - 1, Math.floor((v / maximo) * RAMPA.length));

export function MapaCalor({ mapa, maximo, titulo }: { mapa: Mapa; maximo: number; titulo: string }) {
  const [sobre, setSobre] = useState<Mapa['celulas'][number] | null>(null);
  const c = mapa.celula_m;
  const largura = mapa.colunas * c;
  const fundo = mapa.linhas * c;
  const lugar = ([x, z]: Mapa['celulas'][number]) => `x ${num(x * c)} a ${num((x + 1) * c)} m, z ${num(z * c)} a ${num((z + 1) * c)} m`;
  const ordenadas = [...mapa.celulas].sort((a, b) => b[2] - a[2]);
  return (
    <figure className="heat">
      <figcaption>{titulo}</figcaption>
      <svg viewBox={`-0.1 -0.1 ${largura + 0.2} ${fundo + 0.2}`} role="img" aria-label={`Mapa de permanência, ${titulo}. Valores na tabela abaixo.`} onPointerLeave={() => setSobre(null)}>
        <rect width={largura} height={fundo} className="heat-piso" />
        {mapa.celulas.map((cel) => (
          <rect
            key={`${cel[0]}-${cel[1]}`} x={cel[0] * c + 0.015} y={cel[1] * c + 0.015} width={c - 0.03} height={c - 0.03} rx={0.04}
            fill={RAMPA[faixaDe(cel[2], maximo)]} className={sobre === cel ? 'heat-sobre' : undefined} onPointerEnter={() => setSobre(cel)}
          />
        ))}
        {lojaRaw.gondolas.map((g) => (
          <g key={g.id} pointerEvents="none">
            <rect x={g.centro[0] - g.largura / 2} y={g.centro[1] - g.profundidade / 2} width={g.largura} height={g.profundidade} className="heat-gondola" />
            <text x={g.centro[0]} y={g.centro[1] + 0.2} className="heat-zona">{g.id}</text>
          </g>
        ))}
        <text x={lojaRaw.entrada[0]} y={fundo - 0.12} className="heat-porta">entrada</text>
        <text x={lojaRaw.saida[0]} y={fundo - 0.12} className="heat-porta">saída</text>
      </svg>
      <p className="heat-leitura" aria-hidden="true">
        {sobre ? <><strong>{num(sobre[2])}</strong> {mapa.unidade} • {lugar(sobre)}</> : 'Passe o cursor sobre uma célula para ver o valor.'}
      </p>
      <details>
        <summary>Tabela do mapa ({mapa.celulas.length} células)</summary>
        <div className="table-wrap scroll" tabIndex={0} role="region" aria-label={`Tabela do mapa, ${titulo}`}>
          <table className="replay-table">
            <thead><tr><th scope="col">Célula</th><th scope="col">Pessoa-segundos</th></tr></thead>
            <tbody>{ordenadas.map((cel) => <tr key={`${cel[0]}-${cel[1]}`}><td>{lugar(cel)}</td><td>{num(cel[2], 2)}</td></tr>)}</tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

export function LegendaMapa({ maximo, unidade }: { maximo: number; unidade: string }) {
  return (
    <ul className="heat-legenda" aria-label={`Escala em ${unidade} por célula`}>
      {RAMPA.map((cor, i) => (
        <li key={cor}><span style={{ background: cor }} aria-hidden="true" /> {num((maximo * i) / RAMPA.length)} a {num((maximo * (i + 1)) / RAMPA.length)}</li>
      ))}
    </ul>
  );
}
