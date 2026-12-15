// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { parseStore } from '../../replay/reader';
import { positionAt } from '../../replay/clock';
import { avatarPose } from '../../scene/pose';
import { lerRegistro, lerSnapshot } from './contrato';
import { REGISTROS, snapshotEm } from './fixtures';
import { montarLinha, ocorridos, ultimosPorVisita, visitantesEm } from './linhaDoTempo';
import { criarLeitorSse } from './sse';

const loja = parseStore(snapshotEm(0).planta, 'loja');

describe('linha do tempo', () => {
  it('o limite é o último ponto conhecido do cliente mais atrasado', () => {
    expect(montarLinha([], false).limite).toBe(0);
    expect(montarLinha(REGISTROS.slice(0, 3), false).limite).toBe(1000); // c002 entrou e ainda caminha
    expect(montarLinha(REGISTROS.slice(0, 4), false).limite).toBe(6000);
    expect(montarLinha(REGISTROS.slice(0, 6), false).limite).toBe(7000); // c001 saiu e não conta mais
    expect(montarLinha(REGISTROS, true).limite).toBe(13000);
  });

  it('a revisão ocorre no instante da pendência', () => {
    expect(montarLinha(REGISTROS, true).instantes).toEqual([0, 1000, 6000, 7000, 7000, 12000, 13000]);
  });

  it('busca registros por instante, inclusive nas bordas', () => {
    const { instantes } = montarLinha(REGISTROS, true);
    expect([-1, 0, 999, 1000, 6999, 7000, 99999].map((t) => ocorridos(instantes, t))).toEqual([0, 1, 1, 2, 3, 5, 7]);
  });

  it('cada cliente aparece só entre a entrada e a saída, com o próprio carrinho e posição', () => {
    const linha = montarLinha(REGISTROS, true);
    const em = (t: number) => visitantesEm(linha, ultimosPorVisita(REGISTROS, ocorridos(linha.instantes, t)), t);
    expect(em(500).map((v) => v.id)).toEqual(['c001']);
    expect(em(6500).map((v) => [v.id, v.cart])).toEqual([['c001', { arroz: 1 }], ['c002', {}]]);
    expect(em(12700).map((v) => v.id)).toEqual(['c002']);
    expect(em(20000)).toEqual([]);
    expect(positionAt(em(2000)[0].frames, 2000)).toEqual([3, 7.5]);
    expect(avatarPose(em(6000)[0].frames, 6000, loja).reach).toBe(1);
  });
});

describe('leitura do stream', () => {
  it('remonta mensagens cortadas no meio de um acento e ignora comentários', () => {
    const bytes = new TextEncoder().encode(': ativo\n\nid: 1\nevent: registro\ndata: {"a":"câmera"}\n\nevent: fim\ndata: {}\n\n');
    const ler = criarLeitorSse();
    const tudo = Array.from(bytes, (_b, i) => ler(bytes.slice(i, i + 1))).flat();
    expect(tudo).toEqual([{ event: 'registro', data: '{"a":"câmera"}' }, { event: 'fim', data: '{}' }]);
  });

  it('recusa respostas fora do contrato', () => {
    expect(REGISTROS.every((r) => lerRegistro(r))).toBe(true);
    expect(lerRegistro({ ...REGISTROS[2], quadro: null })).toBeNull();
    expect(lerRegistro({ ...REGISTROS[2], estoque: { arroz: { saldo: -1, contagem: 'confirmada' } } })).toBeNull();
    expect(lerSnapshot(snapshotEm(3))).not.toBeNull();
    expect(lerSnapshot({ ...snapshotEm(3), sessoes: { c001: {} } })).toBeNull();
  });
});
