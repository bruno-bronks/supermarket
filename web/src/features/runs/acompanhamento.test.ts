// @vitest-environment node
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RetailApi } from '../../services/retailApi';
import { ControleAcompanhamento } from './acompanhamento';
import { FIM, msg, REGISTROS, snapshotEm, sse } from './fixtures';

const M = REGISTROS.map(msg);
type Resposta = (init: RequestInit) => Response;
const ativos: ControleAcompanhamento[] = [];
afterEach(() => ativos.splice(0).forEach((c) => c.parar()));

function montar({ streams, snapshots = [], posts = [] }: { streams: Resposta[]; snapshots?: Response[]; posts?: Resposta[] }) {
  const cursores: string[] = [];
  const corpos: string[] = [];
  const buscar = async (url: string, init: RequestInit) => {
    const h = init.headers as Record<string, string>;
    expect(h['X-Demo-Key']).toBe('rio-revisor');
    if (url.endsWith('/stream')) {
      cursores.push(h['Last-Event-ID']);
      const r = streams.shift();
      return r ? r(init) : sse([], 'aberto', init.signal);
    }
    if (init.method === 'POST') {
      corpos.push(init.body as string);
      return posts.shift()!(init);
    }
    return snapshots.shift() ?? Response.json(snapshotEm(0));
  };
  const esperar = vi.fn(async () => {});
  const c = new ControleAcompanhamento(new RetailApi({ fetch: buscar as unknown as typeof fetch, esperar }), 'r-1', esperar);
  ativos.push(c);
  return { c, cursores, corpos, esperar, fim: c.acompanhar() };
}
const ate = (c: ControleAcompanhamento, f: (x: ReturnType<typeof c.ler>) => boolean) => vi.waitFor(() => expect(f(c.ler())).toBe(true));
const falhar = (): Response => { throw new TypeError('rede'); };

describe('ControleAcompanhamento', () => {
  it('acompanha até o fim e confere com o snapshot', async () => {
    const { c, fim } = montar({ streams: [() => sse([...M, FIM])], snapshots: [Response.json(snapshotEm(0)), Response.json(snapshotEm(7, 'encerrada'))] });
    await fim;
    expect(c.ler()).toMatchObject({ conexao: 'encerrada', conferido: true, pendencia: null });
    expect(c.ler().registros).toEqual(REGISTROS);
  });

  it('denuncia diferença entre a tela e o estado final', async () => {
    const errado = { ...snapshotEm(7, 'encerrada'), estoque: snapshotEm(0).estoque };
    const { c, fim } = montar({ streams: [() => sse([...M, FIM])], snapshots: [Response.json(snapshotEm(0)), Response.json(errado)] });
    await fim;
    expect(c.ler().conferido).toBe(false);
    expect(c.ler().mensagem).toMatch(/difere/);
  });

  it('queda: retoma do último cursor, sem repetir nem perder registros', async () => {
    const { c, cursores, fim } = montar({
      streams: [() => sse(M.slice(0, 2), 'cai'), falhar, () => new Response('', { status: 502 }), () => sse([...M.slice(1), FIM])],
      snapshots: [Response.json(snapshotEm(0)), Response.json(snapshotEm(7, 'encerrada'))],
    });
    await fim;
    expect(cursores).toEqual(['0', '2', '2', '2']);
    expect(c.ler().registros.map((r) => r.cursor)).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(c.ler().conferido).toBe(true);
  });

  it('lacuna: não aplica o registro adiantado, lê o snapshot e reabre', async () => {
    const { c, cursores, fim } = montar({
      streams: [() => sse([M[0], M[2]]), () => sse([...M.slice(1), FIM])],
      snapshots: [Response.json(snapshotEm(0)), Response.json(snapshotEm(3)), Response.json(snapshotEm(7, 'encerrada'))],
    });
    await fim;
    expect(cursores).toEqual(['0', '1']);
    expect(c.ler().conferido).toBe(true);
  });

  it('lacuna que se repete vira erro, não laço infinito', async () => {
    const { c, fim } = montar({ streams: Array.from({ length: 9 }, () => () => sse([M[4]])) });
    await fim;
    expect(c.ler()).toMatchObject({ conexao: 'erro', registros: [] });
  });

  it('404 encerra sem insistir nem trocar de perfil', async () => {
    const { c, cursores, fim } = montar({ streams: [], snapshots: [Response.json({ detail: 'Not Found' }, { status: 404 })] });
    await fim;
    expect(c.ler()).toMatchObject({ conexao: 'erro' });
    expect(cursores).toEqual([]);
  });

  it('a pendência só some quando o registro chega pelo stream', async () => {
    let liberar = () => {};
    const { c, corpos } = montar({
      streams: [(i) => {
        const r = sse([M.slice(0, 4).join('')], 'aberto', i.signal);
        const leitor = r.body!.getReader();
        return new Response(new ReadableStream({
          async start(x) {
            x.enqueue((await leitor.read()).value);
            liberar = () => x.enqueue(new TextEncoder().encode(M[4]));
          },
        }), { headers: { 'Content-Type': 'text/event-stream' } });
      }],
      posts: [() => Response.json({ duplicado: false })],
    });
    await ate(c, (x) => !!x.pendencia);
    expect(c.ler().pendencia).toMatchObject({ sessao: 'c002', motivo: 'sem_saldo', saldo: 0, noCarrinho: 0 });
    await Promise.all([c.decidir('ignorar', 'outro'), c.decidir('pegar', 'outro')]); // clique duplo
    expect(corpos.map((b) => JSON.parse(b))).toEqual([{ evento: { id: 'c002-3', session: 'c002', seq: 3, kind: 'revisar', decisao: 'ignorar' }, justificativa: 'outro' }]);
    expect(c.ler().pendencia).not.toBeNull();
    liberar();
    await ate(c, (x) => x.pendencia === null && x.revisao === 'livre');
  });

  it('fila por visita: a mais antiga primeiro, liberada pela contagem posterior à leitura', async () => {
    const [a, b, c1, c2] = REGISTROS;
    const pend = { ...c1, estado: { ...c1.estado, cart: {}, pending: { ...c2.estado.pending!, motivo: 'confianca' } } };
    const op = (cursor: number, base: number) => ({
      cursor, perfil: 'repositor' as const, estoque: c2.estoque, operacao: { id: `t${cursor}`, tipo: 'confirmar' as const, zona: 'B', sku: 'arroz', contado: 0, reposto: 0, base },
    });
    const { c } = montar({ streams: [(i) => sse([a, b, pend, c2, op(5, 2), op(6, 3)].map(msg), 'aberto', i.signal)] });
    await ate(c, (x) => x.registros.length === 6);
    expect(c.ler()).toMatchObject({ pendentes: 2, pendencia: { sessao: 'c001', motivo: 'confianca', conferida: true } });
  });

  it('decisão sem retorno só pode ser reenviada igual; recusa devolve a escolha', async () => {
    const { c, corpos } = montar({
      streams: [(i) => sse(M.slice(0, 4), 'aberto', i.signal)],
      posts: [falhar, falhar, falhar, () => Response.json({ detail: 'Sem unidade' }, { status: 409 })],
    });
    await ate(c, (x) => !!x.pendencia);
    await c.decidir('pegar', 'outro');
    expect(c.ler().revisao).toBe('sem_retorno');
    await c.decidir('ignorar', 'outro');
    expect(corpos).toHaveLength(3);
    await c.reenviarDecisao();
    expect(new Set(corpos).size).toBe(1);
    expect(c.ler()).toMatchObject({ revisao: 'livre', mensagem: expect.stringMatching(/recusada.*409/) });
  });
});
