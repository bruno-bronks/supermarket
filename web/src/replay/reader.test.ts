import { describe, expect, it } from 'vitest';
import { parseReplay, parseStore } from './reader';
import { ReplayError, type Frame } from './types';
import lojaRaw from '../../../examples/loja.json';
import replayRaw from '../../../examples/replay.json';

const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
const store = parseStore(lojaRaw, 'loja.json');

function erro(fn: () => unknown): ReplayError {
  try {
    fn();
  } catch (e) {
    if (e instanceof ReplayError) return e;
    throw e;
  }
  throw new Error('esperava ReplayError');
}

describe('DT01 • leitor do replay', () => {
  it('carrega o JSON fornecido sem alterar valores', () => {
    const r = parseReplay(replayRaw, store, 'replay.json');
    expect(r.frames).toHaveLength(10);
    expect(r.frames.filter((f) => f.evento).map((f) => f.estado.total_centavos)).toEqual([
      0, 2490, 0, 2990, 2990,
    ]);
    expect(r.frames.at(-1)!.estado.closed).toBe(true);
    expect(r.frames.at(-1)!.estoque).toEqual({ cafe: 20, arroz: 11 });
    // Fonte única: o resultado é o próprio arquivo, sem recálculo.
    expect(r.frames).toEqual(replayRaw.frames);
  });

  it('carrega a loja com três gôndolas e M sem contagem', () => {
    expect(store.gondolas.map((g) => g.id)).toEqual(['A', 'B', 'M']);
    expect(store.gondolas[2].estoque).toBeNull();
  });

  it('rejeita arquivo vazio', () => {
    const e = erro(() => parseReplay({ loja: lojaRaw, frames: [] }, store, 'vazio.json'));
    expect(e.arquivo).toBe('vazio.json');
    expect(e.motivo).toMatch(/nenhum quadro/i);
    expect(erro(() => parseReplay(null, store, 'nulo.json')).arquivo).toBe('nulo.json');
  });

  it('rejeita tempo regressivo e aponta o índice', () => {
    const raw = clone(replayRaw);
    raw.frames[4].t_ms = 8000;
    const e = erro(() => parseReplay(raw, store, 'replay.json'));
    expect(e.indice).toBe(4);
    expect(e.motivo).toMatch(/tempo/i);
  });

  it('rejeita tempo repetido', () => {
    const raw = clone(replayRaw);
    raw.frames[2].t_ms = 1500;
    expect(erro(() => parseReplay(raw, store, 'replay.json')).indice).toBe(2);
  });

  it('aceita evento ausente em posições intermediárias', () => {
    const r = parseReplay(replayRaw, store, 'replay.json');
    expect(r.frames[1].evento).toBeUndefined();
    expect(r.frames[4].evento).toBeUndefined();
    expect(r.frames[1].estado.seq).toBe(1);
  });

  it('rejeita quadro fora do schema com motivo legível', () => {
    const raw = clone(replayRaw) as { frames: Record<string, unknown>[] };
    delete raw.frames[3].estado;
    const e = erro(() => parseReplay(raw, store, 'replay.json'));
    expect(e.indice).toBe(3);
    expect(e.motivo).toMatch(/estado/);
  });

  it('rejeita evento fora do contrato event.json', () => {
    const raw = clone(replayRaw);
    (raw.frames[2].evento as Record<string, unknown>).sku = 'feijao';
    const e = erro(() => parseReplay(raw, store, 'replay.json'));
    expect(e.indice).toBe(2);
    expect(e.motivo).toMatch(/evento/i);
  });

  it('rejeita ID de evento repetido', () => {
    const raw = clone(replayRaw);
    raw.frames[3].evento!.id = 'r2';
    expect(erro(() => parseReplay(raw, store, 'replay.json')).motivo).toMatch(/ID/);
  });

  it('rejeita lacuna de sequência na sessão', () => {
    const raw = clone(replayRaw);
    raw.frames[3].evento!.seq = 4;
    const e = erro(() => parseReplay(raw, store, 'replay.json'));
    expect(e.indice).toBe(3);
    expect(e.motivo).toMatch(/sequência/);
  });

  it('rejeita posição fora da planta', () => {
    const raw = clone(replayRaw);
    raw.frames[5].xz = [12.5, 7];
    const e = erro(() => parseReplay(raw, store, 'replay.json'));
    expect(e.indice).toBe(5);
    expect(e.motivo).toMatch(/planta/);
  });

  it('rejeita loja divergente entre arquivos', () => {
    const raw = clone(replayRaw);
    raw.loja.id = 'sul-lab-02';
    expect(erro(() => parseReplay(raw, store, 'replay.json')).motivo).toMatch(/loja/i);
  });

  it('rejeita estoque de SKU desconhecido', () => {
    const raw = clone(replayRaw);
    (raw.frames[0].estoque as Record<string, number>).leite = 3;
    expect(erro(() => parseReplay(raw, store, 'replay.json')).motivo).toMatch(/leite/);
  });

  it('não muta o objeto de entrada', () => {
    const raw = clone(replayRaw);
    const before = JSON.stringify(raw);
    parseReplay(raw, store, 'replay.json');
    expect(JSON.stringify(raw)).toBe(before);
    const frames: Frame[] = parseReplay(raw, store, 'replay.json').frames;
    expect(Object.isFrozen(frames)).toBe(true);
  });
});
