import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { loadReplay } from '../../data';
import { Root } from '../../Root';
import { definirSessao, LABORATORIO, lerSessao } from '../../services/sessao';

type Pedido = { rota: string; metodo: string; cabecalhos: Record<string, string>; corpo?: Record<string, unknown> };
const V = (id: string, papel: string, area: string | null = null, loja = 'rio') => ({ id, loja, papel, area });
const piloto = (vinculos: object[], ativo: string | null, extra = {}) => ({
  modo: 'piloto', teste: false, autenticado: true, pessoa: { id: 'p-1', nome: 'Ana', email: 'ana@exemplo.invalid' }, vinculos, ativo, expira_em: 2_000_000_000, ...extra,
});
const area = (situacao: string) => ({ situacao, documento: 'a'.repeat(64), decisao: null });
const aprovacoes = {
  loja: 'rio', historico: [],
  escopos: ['bancada', 'loja'].map((escopo) => ({ escopo, liberado: false, motivos: [], mesma_pessoa: false, regra: 'b'.repeat(64), areas: { operacao: area('sem decisão'), privacidade: area('sem decisão'), qualidade: area('válida') } })),
};

function abrir(query: string, rotas: Record<string, (corpo?: Record<string, unknown>) => Response>) {
  window.history.pushState({}, '', `/${query}`);
  const pedidos: Pedido[] = [];
  vi.stubGlobal('fetch', async (rota: string, i: RequestInit = {}) => {
    const corpo = i.body ? (JSON.parse(i.body as string) as Record<string, unknown>) : undefined;
    pedidos.push({ rota, metodo: i.method ?? 'GET', cabecalhos: (i.headers ?? {}) as Record<string, string>, corpo });
    const r = rotas[`${i.method ?? 'GET'} ${rota}`];
    if (!r) throw new TypeError(`rota inesperada ${rota}`);
    return r(corpo);
  });
  render(<Root data={loadReplay()} />);
  return pedidos;
}
const sessao = (s: object) => ({ 'GET /v1/auth/session': () => Response.json(s) });
const botao = (name: string | RegExp) => screen.getByRole('button', { name }) as HTMLButtonElement;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  definirSessao(LABORATORIO);
});

describe('acesso no piloto', () => {
  it('o replay não consulta a API', async () => {
    const pedidos = abrir('?webgl=0', {});
    await screen.findByText('Reprodução em tabela');
    expect(pedidos).toEqual([]);
  });

  it('laboratorio ou API sem resposta mantém as telas e as chaves de hoje', async () => {
    for (const rotas of [sessao({ modo: 'laboratorio' }), {}]) {
      const pedidos = abrir('?modo=operacoes', { ...rotas, 'GET /v1/runs': () => Response.json([]) });
      expect(await screen.findByText('Nenhuma execução neste banco.')).toBeTruthy();
      expect(pedidos.find((p) => p.rota === '/v1/runs')!.cabecalhos['X-Demo-Key']).toBe('rio-revisor');
      expect(screen.getAllByRole('button', { name: /Fila de revisão|Prateleiras|Analytics|Assistente/ })).toHaveLength(4);
      cleanup();
    }
  });

  it('sem sessão, só oferece entrar, e explica uma recusa', async () => {
    const pedidos = abrir('?modo=operacoes', sessao({ modo: 'piloto', teste: false, autenticado: false }));
    expect((await screen.findByRole('link', { name: 'Ir para Acesso' })).getAttribute('href')).toBe('/?modo=acesso');
    expect(pedidos.every((p) => p.rota === '/v1/auth/session')).toBe(true);
    cleanup();
    abrir('?modo=acesso&erro=token', sessao({ modo: 'piloto', teste: true, autenticado: false }));
    expect((await screen.findByRole('link', { name: 'Entrar' })).getAttribute('href')).toBe('/v1/auth/login');
    expect(screen.getByRole('alert').textContent).toContain('Nenhum acesso foi dado');
    expect(screen.getByRole('note').textContent).toContain('Provedor de login falso');
  });

  it('mostra só as áreas do papel e nunca envia a chave pública', async () => {
    const pedidos = abrir('?modo=operacoes&area=analytics', { ...sessao(piloto([V('v1', 'repositor')], 'v1')), 'GET /v1/runs': () => Response.json([]) });
    await screen.findByText('Nenhuma execução neste banco.');
    expect(screen.getAllByRole('button', { name: /Fila de revisão|Prateleiras|Analytics|Assistente/ }).map((b) => b.textContent)).toEqual(['Prateleiras']);
    expect(pedidos.some((p) => 'X-Demo-Key' in p.cabecalhos)).toBe(false);
    cleanup();
    abrir('?modo=conectado', sessao(piloto([V('v1', 'revisor')], 'v1')));
    expect(await screen.findByText('O simulador só funciona no modo laboratorio.')).toBeTruthy();
    cleanup();
    abrir('?modo=clientes', sessao(piloto([V('v1', 'gestor')], 'v1')));
    expect(await screen.findByText(/exige o papel revisor. Vínculo em uso: gestor/)).toBeTruthy();
  });

  it('só ação recente da pessoa é informada como uso', async () => {
    const pedidos = abrir('?modo=operacoes', { ...sessao(piloto([V('v1', 'gestor')], 'v1')), 'GET /v1/runs': () => Response.json([]), 'GET /v1/insights': () => Response.json({}) });
    await waitFor(() => expect(pedidos.some((p) => p.rota === '/v1/runs')).toBe(true));
    expect(pedidos.find((p) => p.rota === '/v1/runs')!.cabecalhos).not.toHaveProperty('X-Atividade');
    fireEvent.pointerDown(document.body);
    await waitFor(() => expect(pedidos.filter((p) => p.rota === '/v1/runs').at(-1)!.cabecalhos['X-Atividade']).toBe('1'), { timeout: 6000 });
  });

  it('a perda da sessão fecha a tela', async () => {
    let dentro = true;
    abrir('?modo=operacoes', {
      'GET /v1/auth/session': () => Response.json(dentro ? piloto([V('v1', 'gestor')], 'v1') : { modo: 'piloto', teste: false, autenticado: false }),
      'GET /v1/runs': () => { dentro = false; return Response.json({ detail: 'Entre para continuar' }, { status: 401 }); },
    });
    expect(await screen.findByText('Entre para continuar.')).toBeTruthy();
    expect(screen.queryByLabelText('Execução')).toBeNull();
  });

  it('pessoa escolhe entre os vínculos e vê seu código', async () => {
    const pedidos = abrir('?modo=acesso', { ...sessao(piloto([V('v1', 'revisor'), V('v2', 'gestor', null, 'sul')], null)), 'POST /v1/auth/vinculo': () => Response.json({ ativo: 'v2' }) });
    fireEvent.click(await screen.findByRole('button', { name: 'sul • gestor' }));
    await waitFor(() => expect(pedidos.find((p) => p.metodo === 'POST')?.corpo).toEqual({ vinculo: 'v2' }));
    expect(screen.getByText('p-1')).toBeTruthy();
    cleanup();
    abrir('?modo=acesso', sessao(piloto([], null)));
    expect((await screen.findByRole('status')).textContent).toContain('Informe o código acima');
  });

  it('administrador dá e retira acesso, mas não o próprio', async () => {
    const pessoas = [
      { id: 'p-1', nome: 'Ana', email: 'ana@x', vinculos: [{ id: 'v1', papel: 'administrador', area: null }] },
      { id: 'p-2', nome: 'Bia', email: 'bia@x', vinculos: [{ id: 'v9', papel: 'gestor', area: null }] },
    ];
    const pedidos = abrir('?modo=acesso', {
      ...sessao(piloto([V('v1', 'administrador')], 'v1')), 'GET /v1/access': () => Response.json({ loja: 'rio', pessoas }),
      'GET /v1/approvals': () => Response.json(aprovacoes), 'POST /v1/access': () => Response.json({ duplicado: false, id: 'v3' }), 'POST /v1/access/v9/revoke': () => Response.json({ duplicado: false, id: 'v9' }),
    });
    const bia = (await screen.findByRole('heading', { name: 'Bia' })).closest('li')!;
    expect(screen.getAllByRole('button', { name: 'Dar acesso' })).toHaveLength(1);
    expect(screen.queryByRole('button', { name: /Retirar administrador/ })).toBeNull();
    fireEvent.change(within(bia).getByLabelText('Papel'), { target: { value: 'aprovador' } });
    fireEvent.change(within(bia).getByLabelText('Área'), { target: { value: 'qualidade' } });
    fireEvent.click(botao('Dar acesso'));
    await screen.findByText('Acesso gravado.');
    fireEvent.click(botao('Retirar gestor de Bia'));
    await waitFor(() => expect(pedidos.filter((p) => p.metodo === 'POST').map((p) => [p.rota, p.corpo])).toEqual([
      ['/v1/access', { pessoa: 'p-2', papel: 'aprovador', area: 'qualidade' }], ['/v1/access/v9/revoke', {}],
    ]));
  });

  it('aprovador decide só na sua área, depois de ler, sobre a versão exibida', async () => {
    const pedidos = abrir('?modo=acesso', {
      ...sessao(piloto([V('v1', 'aprovador', 'privacidade')], 'v1')), 'GET /v1/approvals': () => Response.json(aprovacoes),
      'GET /v1/approvals/documents/bancada/privacidade': () => Response.json({ texto: '<b>Termo</b> fictício', documento: 'a'.repeat(64), regra: 'b'.repeat(64), campanha: '{"id": "c1"}' }),
      'GET /v1/approvals/documents/bancada/operacao': () => Response.json({ texto: 'Roteiro', documento: 'c'.repeat(64), regra: 'b'.repeat(64), campanha: null }),
      'POST /v1/approvals': () => Response.json({ duplicado: false }),
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Ler documento de Operação' }));
    await screen.findByText('Roteiro');
    expect(screen.queryByRole('button', { name: 'Aprovar' })).toBeNull();
    await screen.findByText(/Não há campanha de calibração válida/);
    fireEvent.click(botao('Ler documento de Privacidade'));
    await screen.findByText('{"id": "c1"}');
    expect((await screen.findByText('<b>Termo</b> fictício')).querySelector('b')).toBeNull(); // texto, nunca HTML
    expect(botao('Aprovar').disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Justificativa/), { target: { value: 'Li e o descarte está definido.' } });
    expect(botao('Aprovar').disabled).toBe(true);
    fireEvent.click(screen.getByLabelText(/Li esta versão/));
    fireEvent.change(screen.getByLabelText(/Validade/), { target: { value: '91' } });
    expect(botao('Aprovar').disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Validade/), { target: { value: '15' } });
    fireEvent.click(botao('Aprovar'));
    await screen.findByText('Aprovação registrada.');
    expect(pedidos.find((p) => p.metodo === 'POST')!.corpo).toMatchObject({ escopo: 'bancada', area: 'privacidade', decisao: 'aprovar', validade_dias: 15, documento: 'a'.repeat(64), regra: 'b'.repeat(64) });
    expect(within(screen.getByTestId('escopo-loja')).getByText('O uso em loja ainda não tem contrato aprovado.')).toBeTruthy();
  });

  it('resposta fora do formato não vira sessão', () => {
    for (const v of [null, {}, { modo: 'piloto' }, { modo: 'piloto', teste: false, autenticado: true }, piloto([{}], null)]) expect(lerSessao(v)).toBeNull();
  });
});
