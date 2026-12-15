// Integração com a API v0.2 real: npm run test:integration.
import { beforeAll, describe, expect, it } from 'vitest';
import { PERFIS, RetailApi } from '../../services/retailApi';
import { ControleExecucao } from './execucao';

declare const __API__: string;
const nova = (cenario: 'divergencia' | 'confianca' | 'padrao') => {
  const api = new RetailApi({ base: __API__, esperar: async () => {} });
  const c = new ControleExecucao(api);
  c.iniciar(cenario);
  return { api, c };
};
const avancar = async (c: ControleExecucao, n: number) => { for (let i = 0; i < n; i++) await c.avancar(); };
const cafe = async (api: RetailApi) => (await api.indicadores()).funil.find((l) => l.sku === 'cafe')!;

beforeAll(async () => {
  const r = await fetch(`${__API__}/openapi.json`).catch(() => null);
  if (!r?.ok) throw new Error(`API indisponível em ${__API__}`);
});

describe('S2 contra a API real', () => {
  it('retorno perdido após gravar: uma unidade só, também no funil', async () => {
    const { api, c } = nova('padrao');
    const antes = await cafe(api);
    await c.avancar();
    api.perdasDeRetorno = 1;
    await c.avancar();
    expect(c.ler()!.registros[1]).toMatchObject({ duplicado: true, tentativas: 2 });
    expect(c.ler()!.estado).toMatchObject({ seq: 2, cart: { cafe: 1 }, total_centavos: 2490 });
    await avancar(c, 3);
    expect(c.ler()).toMatchObject({ situacao: 'encerrada', estado: { cart: { cafe: 0, arroz: 1 }, total_centavos: 2990 } });
    const depois = await cafe(api);
    expect(depois.retiradas - antes.retiradas).toBe(1);
    expect(depois.devolucoes - antes.devolucoes).toBe(1);
  });

  it('três retornos perdidos: fora de sincronia e recuperação com o mesmo ID', async () => {
    const { api, c } = nova('padrao');
    await c.avancar();
    api.perdasDeRetorno = 3;
    await c.avancar();
    expect(c.ler()!.situacao).toBe('fora_sincronia');
    expect((await api.consultarSessao(c.ler()!.runId)).seq).toBe(2); // gravou, mas ninguém avisou
    await c.reenviar();
    expect(c.ler()!.estado).toMatchObject({ seq: 2, cart: { cafe: 1 }, total_centavos: 2490 });
  });

  it.each([['pegar', 2, 4980 + 2990], ['devolver', 0, 2990], ['ignorar', 1, 2490 + 2990]] as const)(
    'divergência bloqueia a saída até o revisor decidir %s',
    async (decisao, qtd, total) => {
      const { c } = nova('divergencia');
      await avancar(c, 3);
      const { runId } = c.ler()!;
      expect(c.ler()).toMatchObject({ situacao: 'revisao', estado: { cart: { cafe: 1 }, total_centavos: 2490 } });
      const saida = await fetch(`${__API__}/v1/events`, {
        method: 'POST',
        headers: { 'X-Demo-Key': PERFIS.edge, 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: `${runId}-sair`, session: runId, seq: 4, kind: 'sair' }),
      });
      expect(saida.status).toBe(409);
      await c.consultarEvidencia();
      await c.decidir(decisao);
      await avancar(c, 2);
      expect(c.ler()).toMatchObject({ situacao: 'encerrada', estado: { cart: { cafe: qtd, arroz: 1 }, total_centavos: total } });
    },
  );

  it('dois revisores: a segunda decisão é recusada e o estado da API é adotado', async () => {
    const { api, c } = nova('confianca');
    await avancar(c, 4);
    await c.consultarEvidencia();
    const { runId, estado } = c.ler()!;
    const seq = estado!.seq + 1;
    await api.enviarEvento(JSON.stringify({ id: `${runId}-outro`, session: runId, seq, kind: 'revisar', decisao: 'ignorar' }), 'revisor');
    await c.decidir('pegar');
    expect(c.ler()!.situacao).toBe('suspensa');
    await c.reconciliar();
    await c.avancar();
    expect(c.ler()).toMatchObject({ situacao: 'encerrada', estado: { total_centavos: 0 } });
  });

  it('a sessão não é visível para a outra loja', async () => {
    const { c } = nova('padrao');
    await c.avancar();
    const r = await fetch(`${__API__}/v1/sessions/${c.ler()!.runId}`, { headers: { 'X-Demo-Key': 'sul-revisor' } });
    expect(r.status).toBe(404);
  });
});
