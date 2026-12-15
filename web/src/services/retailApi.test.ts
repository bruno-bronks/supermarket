// @vitest-environment node
import { describe, expect, it, vi } from 'vitest';
import { ApiError, RetailApi } from './retailApi';

const estado = (p = {}) => ({ seq: 1, cart: {}, pending: null, closed: false, total_centavos: 0, ...p });
const json = (corpo: unknown, status = 200) => new Response(JSON.stringify(corpo), { status });
const CORPO = JSON.stringify({ id: 'x-1', session: 'x', seq: 1, kind: 'abrir' });

function montar(...respostas: (() => Response | Promise<Response>)[]) {
  const buscar = vi.fn(async (_url: unknown, _init?: RequestInit) => respostas.shift()!());
  const esperar = vi.fn(async (_ms: number) => {});
  return { buscar, esperar, api: new RetailApi({ fetch: buscar as unknown as typeof fetch, esperar }) };
}
const cair = () => {
  throw new TypeError('Failed to fetch');
};
const falha = (p: Promise<unknown>) => p.then(() => { throw new Error('deveria falhar'); }, (e: ApiError) => e);

describe('RetailApi', () => {
  it('repete corpo idêntico em falha transitória, com espera progressiva', async () => {
    const { api, buscar, esperar } = montar(cair, () => new Response('proxy', { status: 500 }), () => json({ duplicado: true, estado: estado() }));
    const r = await api.enviarEvento(CORPO, 'edge');
    expect(r).toMatchObject({ duplicado: true, tentativas: 3 });
    expect(buscar.mock.calls.map((c) => c[1]!.body)).toEqual([CORPO, CORPO, CORPO]);
    expect(esperar.mock.calls.map((c) => c[0])).toEqual([500, 1500]);
  });

  it('para na terceira tentativa', async () => {
    const { api, buscar } = montar(cair, cair, cair, cair);
    expect(await falha(api.enviarEvento(CORPO, 'edge'))).toMatchObject({ tipo: 'transitoria', tentativas: 3 });
    expect(buscar).toHaveBeenCalledTimes(3);
  });

  it.each([[403, 'acesso'], [404, 'acesso'], [409, 'conflito'], [422, 'invalido']])('%i não é repetido', async (status, tipo) => {
    const { api, buscar } = montar(() => json({ detail: 'x' }, status));
    expect(await falha(api.enviarEvento(CORPO, 'edge'))).toMatchObject({ tipo, status });
    expect(buscar).toHaveBeenCalledTimes(1);
  });

  it('422 aponta o campo', async () => {
    const { api } = montar(() => json({ detail: [{ loc: ['body', 'confianca'], msg: 'maior que 1' }] }, 422));
    expect((await falha(api.enviarEvento(CORPO, 'edge'))).detalhe).toBe('confianca: maior que 1');
  });

  it.each([
    ['HTML no lugar de JSON', () => new Response('<!doctype html>')],
    ['total fracionário', () => json({ duplicado: false, estado: estado({ total_centavos: 24.9 }) })],
    ['sequência anterior à enviada', () => json({ duplicado: false, estado: estado({ seq: 0 }) })],
  ])('recusa retorno fora do contrato: %s', async (_n, r) => {
    const { api } = montar(r);
    expect((await falha(api.enviarEvento(CORPO, 'edge'))).tipo).toBe('resposta');
  });

  it('estoura o prazo e trata como transitória', async () => {
    const buscar = ((_u: unknown, i: RequestInit) =>
      new Promise((_ok, erro) => i.signal!.addEventListener('abort', () => erro(new Error('abort'))))) as unknown as typeof fetch;
    const api = new RetailApi({ fetch: buscar, esperar: async () => {}, prazoMs: 5 });
    expect((await falha(api.enviarEvento(CORPO, 'edge'))).tipo).toBe('transitoria');
  });

  it('usa um perfil por finalidade', async () => {
    const { api, buscar } = montar(() => json({ duplicado: false, estado: estado() }), () => json(estado()), () => json({ funil: [], sugestoes: [] }));
    await api.enviarEvento(CORPO, 'edge');
    await api.consultarSessao('x');
    await api.indicadores();
    expect(buscar.mock.calls.map((c) => (c[1]!.headers as Record<string, string>)['X-Demo-Key'])).toEqual(['rio-edge', 'rio-revisor', 'rio-gestor']);
  });
});
