import { describe, expect, it } from 'vitest';
import replayRaw from '../../../examples/replay.json';
import lojaRaw from '../../../examples/loja.json';
import { parseReplay, parseStore } from './reader';
import {
  distanceAt,
  eventIndices,
  frameIndexAt,
  lastMovement,
  nextEventTime,
  positionAt,
  prevEventTime,
  visitTimeline,
} from './clock';

const { frames } = parseReplay(replayRaw, parseStore(lojaRaw, 'loja.json'), 'replay.json');

describe('DT02 • busca por tempo', () => {
  it.each([
    [0, 0, 0, { cafe: 20, arroz: 12 }],
    [4999, 1, 0, { cafe: 20, arroz: 12 }],
    [5000, 2, 2490, { cafe: 19, arroz: 12 }],
    [8499, 2, 2490, { cafe: 19, arroz: 12 }],
    [8500, 3, 0, { cafe: 20, arroz: 12 }],
    [17500, 6, 2990, { cafe: 20, arroz: 11 }],
    [27500, 9, 2990, { cafe: 20, arroz: 11 }],
  ])('t=%i ms → quadro %i, %i centavos', (t, i, total, estoque) => {
    const idx = frameIndexAt(frames, t);
    expect(idx).toBe(i);
    expect(frames[idx].estado.total_centavos).toBe(total);
    expect(frames[idx].estoque).toEqual(estoque);
  });

  it('limita instantes fora do intervalo', () => {
    expect(frameIndexAt(frames, -10)).toBe(0);
    expect(frameIndexAt(frames, 99999)).toBe(9);
  });

  it('interpola somente a posição', () => {
    expect(positionAt(frames, 750)).toEqual([1.5, 7.5]);
    expect(positionAt(frames, 6000)).toEqual([2, 4]); // espera em A, pés parados
    expect(positionAt(frames, 27500)).toEqual([11, 8]);
    expect(positionAt(frames, 40000)).toEqual([11, 8]); // último quadro mantém posição
  });

  it('acumula distância só quando há deslocamento', () => {
    expect(distanceAt(frames, 5000)).toBeCloseTo(distanceAt(frames, 8500), 9);
    expect(distanceAt(frames, 1500)).toBeCloseTo(Math.SQRT2, 9);
    expect(distanceAt(frames, 27500)).toBeGreaterThan(distanceAt(frames, 26500));
  });

  it('navega por evento', () => {
    expect(eventIndices(frames)).toEqual([0, 2, 3, 6, 9]);
    expect(nextEventTime(frames, 0)).toBe(5000);
    expect(nextEventTime(frames, 5000)).toBe(8500);
    expect(nextEventTime(frames, 27500)).toBeNull();
    expect(prevEventTime(frames, 8500)).toBe(5000);
    expect(prevEventTime(frames, 9000)).toBe(8500);
    expect(prevEventTime(frames, 0)).toBeNull();
  });

  it('último movimento por SKU, com “sem movimentação” antes do primeiro', () => {
    expect(lastMovement(frames, 4999, 'cafe')).toBeNull();
    expect(lastMovement(frames, 5000, 'cafe')).toMatchObject({ t_ms: 5000, movimento: 'pegar', saldo: 19 });
    expect(lastMovement(frames, 9000, 'cafe')).toMatchObject({ t_ms: 8500, movimento: 'devolver', saldo: 20 });
    expect(lastMovement(frames, 17499, 'arroz')).toBeNull();
    expect(lastMovement(frames, 17500, 'arroz')).toMatchObject({ movimento: 'pegar', saldo: 11 });
  });

  it('recompõe a linha temporal da visita até t, inclusive ao voltar', () => {
    expect(visitTimeline(frames, 27500).map((e) => e.id)).toEqual(['r1', 'r2', 'r3', 'r4', 'r5']);
    expect(visitTimeline(frames, 8499).map((e) => e.id)).toEqual(['r1', 'r2']);
  });
});
