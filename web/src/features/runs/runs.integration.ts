// Acompanhamento contra a API real: npm run test:integration.
import { describe, expect, it, vi } from 'vitest';
import { RetailApi } from '../../services/retailApi';
import { ControleAcompanhamento } from './acompanhamento';

declare const __API__: string;

describe('S3 contra a API real', () => {
  it('última unidade disputada: stream ao vivo, queda, revisão e conferência final', async () => {
    let conexoes = 0;
    let derrubar = () => {};
    const buscar: typeof fetch = async (url, init) => {
      if (!String(url).endsWith('/stream')) return fetch(url, init);
      conexoes++;
      const corte = new AbortController();
      derrubar = () => corte.abort();
      return fetch(url, { ...init, signal: AbortSignal.any([init!.signal!, corte.signal]) });
    };
    const api = new RetailApi({ base: __API__, fetch: buscar });
    const post = (rota: string, corpo: object) => api.pedirJson(rota, 'edge', JSON.stringify(corpo));
    const { run_id } = (await post('/v1/runs', {
      id: `int-${crypto.randomUUID()}`, semente: 1, modo: 'simulado', motor_versao: 'teste',
      parametros: { clientes: 2, intervalo_chegada_ms: 1000, itens_por_cliente: 1, estoque_inicial: { arroz: 1 } },
    })) as { run_id: string };
    let t = 0;
    const ev = (session: string, seq: number, resto: object) =>
      post(`/v1/runs/${run_id}/events`, { evento: { id: `${session}-${seq}`, session, seq, ...resto }, quadro: { zona: null, caminho: [[(t += 1000), 1, 8]] } });
    const pegar = { kind: 'observar', sku: 'arroz', camera: 'pegar', balanca: 'pegar', confianca: 0.99 };

    const c = new ControleAcompanhamento(api, run_id, async () => {});
    const fim = c.acompanhar();
    const ate = (f: (x: ReturnType<typeof c.ler>) => boolean) => vi.waitFor(() => expect(f(c.ler())).toBe(true), { timeout: 10000 });

    await ev('c1', 1, { kind: 'abrir' });
    await ate((x) => x.registros.length === 1 && x.conexao === 'ao_vivo');
    derrubar();
    await ev('c2', 1, { kind: 'abrir' });
    await ev('c1', 2, pegar);
    await ev('c2', 2, pegar);
    await ate((x) => x.pendencia?.motivo === 'sem_saldo');
    expect(conexoes).toBeGreaterThan(1);
    await expect(ev('c1', 3, { kind: 'sair' })).rejects.toMatchObject({ status: 409 }); // pausa global

    await c.decidir('pegar', 'outro');
    expect(c.ler().mensagem).toMatch(/409/);
    await c.decidir('ignorar', 'outro');
    await ate((x) => x.pendencia === null);
    await ev('c1', 3, { kind: 'sair' });
    await ev('c2', 4, { kind: 'sair' });
    await api.pedirJson(`/v1/runs/${run_id}/finish`, 'edge', '{}');
    await fim;
    expect(c.ler()).toMatchObject({ conexao: 'encerrada', conferido: true });
    expect(c.ler().registros.at(-1)!.estoque.arroz).toEqual({ saldo: 0, contagem: 'incerta' });
  });
});
