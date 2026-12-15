// @vitest-environment node
import { describe, expect, it } from 'vitest';
import lojaRaw from '../../../../examples/loja.json';
import { parseStore } from '../../replay/reader';
import { criarRoteiro, ESTADO_VAZIO, novoRunId, quadrosDaCena } from './roteiro';

const loja = parseStore(lojaRaw, 'loja.json');

describe('roteiro conectado', () => {
  it('IDs são curtos, válidos no contrato e não se repetem', () => {
    const ids = Array.from({ length: 500 }, novoRunId);
    expect(new Set(ids).size).toBe(500);
    for (const id of ids) expect(`${id}-100000`).toMatch(/^[a-zA-Z0-9_-]{1,48}$/);
  });

  it('descarta IDs do arquivo e só altera a leitura do cenário', () => {
    const base = criarRoteiro('padrao');
    expect(JSON.stringify(base)).not.toMatch(/V01|"r\d"|seq/);
    const difere = (c: 'divergencia' | 'confianca') =>
      criarRoteiro(c).flatMap((p, i) => (JSON.stringify(p) === JSON.stringify(base[i]) ? [] : [p.acao]));
    expect(difere('divergencia')).toEqual([{ kind: 'observar', sku: 'cafe', camera: 'devolver', balanca: 'pegar', confianca: 0.99 }]);
    expect(difere('confianca')).toEqual([{ kind: 'observar', sku: 'arroz', camera: 'pegar', balanca: 'pegar', confianca: 0.9 }]);
  });

  it('a cena só recebe evento, carrinho e estoque depois da confirmação', () => {
    const r = criarRoteiro('padrao');
    expect(quadrosDaCena(r, 2, new Map(), loja)[2]).toMatchObject({ estado: ESTADO_VAZIO, estoque: { cafe: 20, arroz: 12 } });
    expect(quadrosDaCena(r, 2, new Map(), loja)[2].evento).toBeUndefined();
    const estado = { seq: 2, cart: { cafe: 1 }, pending: null, closed: false, total_centavos: 2490 };
    const evento = { id: 'x-2', session: 'x', seq: 2, kind: 'observar' as const };
    expect(quadrosDaCena(r, 2, new Map([[2, { evento, estado }]]), loja)[2]).toMatchObject({ evento, estado, estoque: { cafe: 19, arroz: 12 } });
  });
});
