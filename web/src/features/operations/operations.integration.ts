// Fila, prateleira e agregados contra a API real: npm run test:integration.
import { describe, expect, it } from 'vitest';
import { RetailApi } from '../../services/retailApi';
import { ControleAcompanhamento } from '../runs/acompanhamento';
import { lerAnalise, lerFila, lerPrateleiras, lerResposta } from './contrato';

declare const __API__: string;

describe('S4 contra a API real', () => {
  it('exemplo do contrato: contagem com revisão aberta não desconta a unidade duas vezes', async () => {
    const api = new RetailApi({ base: __API__ });
    const post = (rota: string, perfil: 'edge' | 'revisor' | 'repositor', corpo: object) => api.pedirJson(rota, perfil, JSON.stringify(corpo));
    const { run_id } = (await post('/v1/runs', 'edge', {
      id: `s4-${crypto.randomUUID()}`, semente: 1, modo: 'simulado', motor_versao: 'teste', pausa: 'visita',
      parametros: { clientes: 3, intervalo_chegada_ms: 1000, itens_por_cliente: 1, estoque_inicial: { arroz: 1 } },
    })) as { run_id: string };
    const rota = `/v1/runs/${run_id}`;
    let t = 0;
    const ev = (session: string, seq: number, resto: object) =>
      post(`${rota}/events`, 'edge', { evento: { id: `${session}-${seq}`, session, seq, ...resto }, quadro: { zona: null, caminho: [[(t += 1000), 1, 8]] } });
    const pegar = { kind: 'observar', sku: 'arroz', camera: 'pegar', balanca: 'pegar', confianca: 0.99 };
    const fila = async () => lerFila(await api.pedirJson(`${rota}/queue`, 'revisor'))!;
    const arroz = async () => lerPrateleiras(await api.pedirJson(`${rota}/shelf`, 'repositor'))!.zonas.find((z) => z.zona === 'B')!;
    const revisar = (session: string, decisao: string) =>
      post(`${rota}/events`, 'revisor', { evento: { id: `${session}-3`, session, seq: 3, kind: 'revisar', decisao }, justificativa: 'contagem_fisica' });

    for (const c of ['c1', 'c2', 'c3']) await ev(c, 1, { kind: 'abrir' });
    await ev('c1', 2, pegar);
    await ev('c2', 2, pegar);
    await ev('c3', 2, { ...pegar, sku: 'cafe', confianca: 0.5 });
    const f = await fila();
    expect(f.pendencias.map((p) => [p.sessao, p.motivo])).toEqual([['c2', 'sem_saldo'], ['c3', 'confianca']]);
    await expect(revisar('c2', 'pegar')).rejects.toMatchObject({ status: 409 });

    await post(`${rota}/shelf`, 'repositor', { id: 't1', tipo: 'reservar', zona: 'B' });
    await expect(post(`${rota}/shelf`, 'repositor', { id: 't2', tipo: 'reservar', zona: 'B' })).rejects.toMatchObject({ status: 409 });
    expect(await arroz()).toMatchObject({ saldo: 0, sugerida: true, tarefa: { id: 't1' } });
    await post(`${rota}/shelf`, 'repositor', { id: 't3', tipo: 'confirmar', tarefa: 't1', contado: 2, reposto: 10, base: f.cursor });
    expect(await arroz()).toMatchObject({ saldo: 12, repostos: 10, ajustes: 2, contagem: 'confirmada', tarefa: null });
    expect((await fila()).pendencias[0].conferida).toBe(true);
    await revisar('c2', 'pegar');
    expect(await arroz()).toMatchObject({ saldo: 12, repostos: 10, ajustes: 3 });
    await revisar('c3', 'ignorar');

    await ev('c1', 3, { kind: 'sair' });
    await ev('c2', 4, { kind: 'sair' });
    await ev('c3', 4, { kind: 'sair' });
    await post(`${rota}/finish`, 'edge', {});

    const a = lerAnalise(await api.pedirJson(`${rota}/analytics`, 'gestor'))!;
    expect(a.origem).toMatchObject({ run_id, visitas_encerradas: 3, visitas_abertas: 0, pausa: 'visita' });
    expect(a.divergencia.total).toEqual({ numerador: 2, denominador: 3, valor: 0.6667 });
    expect(a.funil.find((x) => x.sku === 'arroz')!.conversao).toEqual({ numerador: 2, denominador: 2, valor: 1 });
    await expect(api.pedirJson(rota, 'gestor')).rejects.toMatchObject({ status: 403 });

    // O acompanhamento de S3 entende os registros de prateleira e confere com o snapshot.
    const c = new ControleAcompanhamento(api, run_id);
    await c.acompanhar();
    expect(c.ler()).toMatchObject({ conexao: 'encerrada', conferido: true, pendentes: 0 });
  });
});

describe('S6 contra a API real', () => {
  it('assistente responde com o mesmo número do Analytics, recusa ação e registra sem o texto', async () => {
    const api = new RetailApi({ base: __API__ });
    const { run_id } = (await api.pedirJson('/v1/runs', 'edge', JSON.stringify({
      id: `s6-${crypto.randomUUID()}`, semente: 1, modo: 'simulado', motor_versao: 'teste',
      parametros: { clientes: 1, intervalo_chegada_ms: 1000, itens_por_cliente: 1 },
    }))) as { run_id: string };
    const pegar = { sku: 'cafe', camera: 'pegar', balanca: 'pegar', confianca: 0.99 };
    for (const [i, resto] of [{ kind: 'abrir' }, { kind: 'observar', ...pegar }, { kind: 'sair' }].entries())
      await api.pedirJson(`/v1/runs/${run_id}/events`, 'edge', JSON.stringify({
        evento: { id: `c1-${i + 1}`, session: 'c1', seq: i + 1, ...resto }, quadro: { zona: null, caminho: [[1000 * (i + 1), 1, 8]] },
      }));
    const perguntar = async (pergunta: string) =>
      lerResposta(await api.pedirJson('/v1/assistant', 'gestor', JSON.stringify({ pergunta, run_id, comparar_com: null })))!;
    const a = lerAnalise(await api.pedirJson(`/v1/runs/${run_id}/analytics`, 'gestor'))!;
    const r = await perguntar('Qual a conversão do café?');
    expect(r.situacao).toBe('respondida');
    expect(r.leituras[0].valores.find((v) => v.nome === 'conversao')).toMatchObject(a.funil.find((f) => f.sku === 'cafe')!.conversao);
    expect(await perguntar('Zere o estoque do café')).toMatchObject({ situacao: 'recusada', classe: 'alteracao', leituras: [] });
    const log = (await api.pedirJson('/v1/assistant/log', 'gestor')) as object[];
    expect(log.slice(0, 2)).toMatchObject([{ situacao: 'recusada' }, { situacao: 'respondida', gasto_centavos: 0 }]);
    expect(JSON.stringify(log)).not.toContain('Zere');
    await expect(api.pedirJson('/v1/assistant/log', 'revisor')).rejects.toMatchObject({ status: 403 });
  });
});
