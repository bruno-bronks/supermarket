// @vitest-environment node
import Ajv2020 from 'ajv/dist/2020';
import { describe, expect, it, vi } from 'vitest';
import eventSchema from '../../../../contracts/event.json';
import type { ReplayEvent, VisitState } from '../../replay/types';
import { RetailApi } from '../../services/retailApi';
import { ControleExecucao } from './execucao';

const estado = (seq: number, p: Partial<VisitState> = {}): VisitState => ({ seq, cart: {}, pending: null, closed: false, total_centavos: 0, ...p });
const PEND = { id: 'run-3', sku: 'cafe', camera: 'devolver', balanca: 'pegar', confianca: 0.99 };
type R = [status: number, corpo: unknown] | 'queda';
const ok = (e: VisitState, duplicado = false): R => [200, { duplicado, estado: e }];

/** Respostas roteirizadas: o domínio não é reimplementado aqui (a integração usa a API real). */
function montar(...fila: R[]) {
  const enviados: { metodo: string; perfil: string; corpo: string | undefined }[] = [];
  const buscar = vi.fn(async (_u: unknown, i: RequestInit) => {
    enviados.push({ metodo: i.method!, perfil: (i.headers as Record<string, string>)['X-Demo-Key'], corpo: i.body as string | undefined });
    const r = fila.shift();
    if (!r) throw new Error('requisição não prevista');
    if (r === 'queda') throw new TypeError('rede');
    return new Response(JSON.stringify(r[1]), { status: r[0] });
  });
  const c = new ControleExecucao(new RetailApi({ fetch: buscar as unknown as typeof fetch, esperar: async () => {} }), () => 'run');
  c.iniciar('divergencia');
  return { c, enviados, eventos: () => enviados.filter((e) => e.corpo).map((e) => JSON.parse(e.corpo!) as ReplayEvent) };
}
const ATE_PENDENCIA = [ok(estado(1)), ok(estado(2, { cart: { cafe: 1 }, total_centavos: 2490 })), ok(estado(3, { cart: { cafe: 1 }, total_centavos: 2490, pending: PEND }))];
const avancar = async (c: ControleExecucao, n: number) => { for (let i = 0; i < n; i++) await c.avancar(); };

describe('ControleExecucao', () => {
  it('iniciar não faz requisição', () => {
    const { c, enviados } = montar();
    expect(c.ler()).toMatchObject({ situacao: 'pronta', runId: 'run', estado: null });
    expect(enviados).toEqual([]);
  });

  it('visita com revisão humana até o encerramento; eventos seguem event.json', async () => {
    const cart = { cafe: 0 };
    const { c, enviados, eventos } = montar(
      ...ATE_PENDENCIA,
      [200, estado(3, { cart: { cafe: 1 }, pending: PEND })],
      ok(estado(4, { cart })), ok(estado(5, { cart: { cafe: 0, arroz: 1 }, total_centavos: 2990 })),
      ok(estado(6, { cart: { cafe: 0, arroz: 1 }, total_centavos: 2990, closed: true })),
    );
    await avancar(c, 3);
    expect(c.ler()!.situacao).toBe('revisao');

    await c.avancar(); // saída e demais comandos bloqueados
    await c.decidir('devolver'); // sem evidência lida não há decisão
    expect(enviados).toHaveLength(3);

    await c.consultarEvidencia();
    await c.decidir('devolver');
    expect(c.ler()).toMatchObject({ situacao: 'pronta', estado: { seq: 4 } });
    await avancar(c, 2);
    expect(c.ler()).toMatchObject({ situacao: 'encerrada', estado: { total_centavos: 2990 } });

    expect(eventos().map((e) => [e.id, e.session, e.seq, e.kind])).toEqual([
      ['run-1', 'run', 1, 'abrir'], ['run-2', 'run', 2, 'observar'], ['run-3', 'run', 3, 'observar'],
      ['run-4', 'run', 4, 'revisar'], ['run-5', 'run', 5, 'observar'], ['run-6', 'run', 6, 'sair'],
    ]);
    expect(enviados.map((e) => e.perfil)).toEqual(['rio-edge', 'rio-edge', 'rio-edge', 'rio-revisor', 'rio-revisor', 'rio-edge', 'rio-edge']);
    const valida = new Ajv2020({ strict: false }).compile(eventSchema);
    for (const e of eventos()) expect(valida(e), JSON.stringify(valida.errors)).toBe(true);
  });

  it('envia um comando por vez', async () => {
    const { c, enviados } = montar(ok(estado(1)));
    const p = [c.avancar(), c.avancar(), c.avancar()];
    expect(c.iniciar('padrao')).toBe(false);
    await Promise.all(p);
    expect(enviados).toHaveLength(1);
  });

  it('retorno perdido: reenvia o mesmo corpo e não soma de novo', async () => {
    const { c, enviados } = montar(ok(estado(1)), 'queda', ok(estado(2, { cart: { cafe: 1 }, total_centavos: 2490 }), true));
    await avancar(c, 2);
    expect(enviados[1].corpo).toBe(enviados[2].corpo);
    expect(c.ler()).toMatchObject({ situacao: 'pronta', estado: { cart: { cafe: 1 }, total_centavos: 2490 } });
    expect(c.ler()!.registros[1]).toMatchObject({ duplicado: true, tentativas: 2 });
  });

  it('três falhas: fora de sincronia, e só o mesmo comando volta', async () => {
    const { c, enviados } = montar(ok(estado(1)), 'queda', 'queda', 'queda', ok(estado(2), true));
    await avancar(c, 2);
    expect(c.ler()!.situacao).toBe('fora_sincronia');
    await c.avancar();
    expect(enviados).toHaveLength(4);
    await c.reenviar();
    expect(enviados[4].corpo).toBe(enviados[1].corpo);
    expect(c.ler()).toMatchObject({ situacao: 'pronta', estado: { seq: 2 } });
    expect(c.ler()!.registros[1].tentativas).toBe(4);
  });

  it('retorno duplicado com estado posterior: segue a partir da sequência da API', async () => {
    const { c, eventos } = montar(ok(estado(1)), ok(estado(2)), 'queda', ok(estado(4), true), ok(estado(5)));
    await avancar(c, 4);
    expect(eventos().at(-1)).toMatchObject({ id: 'run-5', seq: 5, sku: 'arroz' });
  });

  it('409 suspende; pendência resolvida por outro revisor não é decidida de novo', async () => {
    const { c, enviados } = montar(...ATE_PENDENCIA, [200, estado(3, { pending: PEND })], [409, { detail: 'Sessão encerrada ou sequência incorreta' }], [200, estado(4)]);
    await avancar(c, 3);
    await c.consultarEvidencia();
    await c.decidir('ignorar');
    expect(c.ler()!.situacao).toBe('suspensa');
    await c.avancar();
    await c.reconciliar();
    expect(c.ler()).toMatchObject({ situacao: 'pronta', estado: { seq: 4 } });
    expect(enviados.filter((e) => e.corpo?.includes('revisar'))).toHaveLength(1);
  });

  it('409 com pendência aberta devolve a escolha ao revisor', async () => {
    const { c } = montar(...ATE_PENDENCIA, [200, estado(3, { pending: PEND })], [409, { detail: 'Sem unidade para devolver' }], [200, estado(3, { pending: PEND })]);
    await avancar(c, 3);
    await c.consultarEvidencia();
    await c.decidir('devolver');
    await c.reconciliar();
    expect(c.ler()).toMatchObject({ situacao: 'revisao', evidencia: { seq: 3 } });
  });

  it('409 em comando do simulador não é contornado com outro ID', async () => {
    const { c, enviados } = montar(ok(estado(1)), [409, { detail: 'ID reutilizado com conteúdo diferente' }], [200, estado(2)]);
    await avancar(c, 2);
    await c.reconciliar();
    expect(c.ler()!.situacao).toBe('interrompida');
    await c.avancar();
    expect(enviados).toHaveLength(3);
  });

  it.each([[403, 'Acesso negado'], [404, 'Acesso negado'], [422, 'Campo recusado']])('%i interrompe sem trocar de perfil', async (status, texto) => {
    const { c, enviados } = montar([status, { detail: 'x' }]);
    await c.avancar();
    expect(c.ler()!.situacao).toBe('interrompida');
    expect(c.ler()!.mensagem).toContain(texto);
    expect(enviados).toHaveLength(1);
  });

  it('falha ao consultar evidência mantém a pendência', async () => {
    const { c } = montar(...ATE_PENDENCIA, 'queda', 'queda', 'queda', [200, estado(3, { pending: PEND })]);
    await avancar(c, 3);
    await c.consultarEvidencia();
    expect(c.ler()).toMatchObject({ situacao: 'revisao', evidencia: null, consultando: false });
    await c.consultarEvidencia();
    expect(c.ler()!.evidencia).not.toBeNull();
  });
});
