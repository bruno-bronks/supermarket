import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { RetailApi } from '../../services/retailApi';
import { snapshotEm } from '../runs/fixtures';
import { diferencas, montarConsulta } from './Analytics';
import { lerAnalise, type Analise } from './contrato';
import { gerarCsv } from './csv';
import { faixaDe } from './MapaCalor';
import { OperacoesApp } from './OperacoesApp';

const tx = (n: number, d: number) => ({ numerador: n, denominador: d, valor: d ? n / d : null });
const motivos = { divergencia: 1, sinal_unico: 0, confianca: 0, sem_saldo: 1 };
const item = (sessao: string, motivo: string, zona: string, extra = {}) => ({
  sessao, seq: 2, cursor: 9, motivo, sku: zona === 'A' ? 'cafe' : 'arroz', zona, camera: 'pegar', balanca: null, confianca: 0.9,
  saldo: 5, no_carrinho: 0, conferida: false, aberta_em: '2026-12-15T16:20:05Z', ...extra,
});
const leitura = { cursor: 22, situacao: 'aberta', lida_em: '2026-12-15T16:21:00Z' };
const zonaB = {
  zona: 'B', sku: 'arroz', saldo: 0, minimo: 3, contagem: 'incerta', repostos: 0, ajustes: 0, sugerida: true, tarefa: null, ultima_contagem: null,
};
const zonaM = { zona: 'M', sku: null, saldo: null, minimo: null, contagem: null, repostos: null, ajustes: null, sugerida: false, tarefa: null, ultima_contagem: null };

export function analise(id: string, p: { maximo?: number; semente?: number } = {}): Analise {
  const maximo = p.maximo ?? 10;
  return {
    origem: {
      ...leitura, situacao: 'encerrada', run_id: `r-${id}`, id, loja: 'rio-lab-01', modo: 'simulado', semente: p.semente ?? 42, parametros: { clientes: 2 },
      pausa: 'execucao', periodo: { de_ms: 0, ate_ms: null }, zona: null, visitas_abertas: 0, visitas_encerradas: 2, duracao_ms: 10000,
    },
    avisos: [],
    fila: { abertas: 2, por_motivo: motivos, mais_antiga_em: '2026-12-15T16:20:05Z' },
    funil: [
      { sku: 'cafe', retiradas: 8, devolucoes: 5, conversao: tx(3, 8), desistencia: tx(5, 8), fracao_devolvida: tx(5, 8) },
      { sku: 'arroz', retiradas: 0, devolucoes: 0, conversao: tx(0, 0), desistencia: tx(0, 0), fracao_devolvida: tx(0, 0) },
    ],
    sugestoes: [],
    divergencia: { total: tx(2, 16), por_motivo: motivos },
    disponibilidade: ['cafe', 'arroz'].map((sku) => ({ sku, zona: 'A', ruptura_ms: 0, abaixo_minimo_ms: 2500, incerta_ms: 0, observado_ms: 10000 })),
    reposicao: ['cafe', 'arroz'].map((sku) => ({ sku, tarefas: 1, repostos: 4, diferenca: -2 })),
    permanencia: [{ zona: 'A', visitas: 2, pessoa_segundos: 9, media_s: 4.5 }],
    mapa: { celula_m: 0.5, colunas: 24, linhas: 18, unidade: 'pessoa-segundos', fonte: 'Trajeto gerado', maximo, celulas: [[2, 16, 1], [10, 8, maximo]] },
  } as Analise;
}

function montar(rotas: Record<string, (corpo?: string) => Response>, query: string) {
  window.history.pushState({}, '', `/?modo=operacoes&execucao=r-1&${query}`);
  const pedidos: { rota: string; chave: string; corpo?: string }[] = [];
  const buscar = async (url: string, i: RequestInit) => {
    const corpo = i.body as string | undefined;
    pedidos.push({ rota: url, chave: (i.headers as Record<string, string>)['X-Demo-Key'], corpo });
    const r = rotas[`${i.method} ${url.split('?')[0].replace('/v1/runs', '')}`];
    if (url === '/v1/runs') return Response.json([snapshotEm(4), { ...snapshotEm(4), run_id: 'r-2', id: 'outra' }]);
    if (url === '/v1/insights') return Response.json({ funil: [], sugestoes: [] });
    if (!r) throw new Error(`rota inesperada ${i.method} ${url}`);
    return r(corpo);
  };
  render(<OperacoesApp api={new RetailApi({ fetch: buscar as unknown as typeof fetch, esperar: async () => {} })} />);
  return { pedidos, posts: () => pedidos.filter((p) => p.corpo) };
}
const botao = (name: string | RegExp, dentro: HTMLElement = document.body) => within(dentro).getByRole('button', { name }) as HTMLButtonElement;
const falha = () => Response.json({}, { status: 503 });

beforeEach(() => void vi.useRealTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe('fila', () => {
  const fila = () => Response.json({ ...leitura, pendencias: [item('c1', 'divergencia', 'A'), item('c2', 'sem_saldo', 'B', { saldo: 0 }), item('c3', 'sem_saldo', 'B', { saldo: 0, conferida: true })] });

  it('filtra por motivo e zona, exige justificativa e grava só por clique', async () => {
    const m = montar({ 'GET /r-1/queue': fila, 'POST /r-1/events': () => Response.json({ duplicado: false }) }, 'area=fila');
    const c1 = await screen.findByTestId('pendencia-c1');
    expect(botao('Ignorar leitura', c1).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Motivo'), { target: { value: 'sem_saldo' } });
    expect(screen.queryByTestId('pendencia-c1')).toBeNull();
    for (const [id, bloqueada] of [['pendencia-c2', true], ['pendencia-c3', false]] as const) {
      const cartao = screen.getByTestId(id);
      fireEvent.change(within(cartao).getByLabelText('Justificativa'), { target: { value: 'contagem_fisica' } });
      expect(botao('Confirmar retirada', cartao).disabled).toBe(bloqueada);
    }
    expect(m.posts()).toEqual([]);
    fireEvent.click(botao('Confirmar retirada', screen.getByTestId('pendencia-c3')));
    await screen.findByText(/Decisão gravada para c3/);
    expect(m.posts().map((p) => [p.chave, JSON.parse(p.corpo!)])).toEqual([['rio-revisor', {
      evento: { id: 'c3-3', session: 'c3', seq: 3, kind: 'revisar', decisao: 'pegar' }, justificativa: 'contagem_fisica',
    }]]);
    expect(new Set(m.pedidos.map((p) => p.chave))).toEqual(new Set(['rio-revisor']));
  });

  it('com a leitura falhando, mostra atraso, mantém os dados e bloqueia ações', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let cair = false;
    montar({ 'GET /r-1/queue': () => (cair ? falha() : fila()) }, 'area=fila');
    const c1 = await screen.findByTestId('pendencia-c1');
    fireEvent.change(within(c1).getByLabelText('Justificativa'), { target: { value: 'outro' } });
    expect(botao('Ignorar leitura', c1).disabled).toBe(false);
    cair = true;
    await act(() => vi.advanceTimersByTimeAsync(2500));
    expect(await screen.findByText(/Dados atrasados/)).toBeTruthy();
    expect(botao('Ignorar leitura', screen.getByTestId('pendencia-c1')).disabled).toBe(true);
    cair = false;
    await act(() => vi.advanceTimersByTimeAsync(2500));
    await waitFor(() => expect(screen.queryByText(/Dados atrasados/)).toBeNull());
  });
});

describe('prateleiras', () => {
  it('a contagem guarda o registro conhecido ao digitar; sem retorno, reenvia o mesmo corpo', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let cursor = 22;
    let cair = true;
    const tarefa = { id: 't-01', reservada_em: '2026-12-15T16:20:30Z' };
    const m = montar({
      'GET /r-1/shelf': () => Response.json({ ...leitura, cursor, zonas: [{ ...zonaB, tarefa }, zonaM] }),
      'POST /r-1/shelf': () => (cair ? falha() : Response.json({ duplicado: true })),
    }, 'area=prateleiras');
    const b = await screen.findByTestId('zona-B');
    expect(screen.getByText('Sem contagem.')).toBeTruthy();
    expect(botao(/Confirmar contagem/, b).disabled).toBe(true);
    fireEvent.change(within(b).getByLabelText('Contado antes de repor'), { target: { value: '2' } });
    cursor = 30; // a execução avança enquanto a pessoa repõe
    await act(() => vi.advanceTimersByTimeAsync(2500));
    fireEvent.change(within(b).getByLabelText('Unidades repostas'), { target: { value: '1,5' } });
    expect(botao(/Confirmar contagem/, b).disabled).toBe(true);
    fireEvent.change(within(b).getByLabelText('Unidades repostas'), { target: { value: '10' } });
    expect(within(b).getByText(/referente ao registro 22/)).toBeTruthy();
    fireEvent.click(botao(/Confirmar contagem/, b));
    const reenviar = await screen.findByRole('button', { name: 'Reenviar o mesmo comando' });
    expect(botao('Liberar tarefa', b).disabled).toBe(true);
    cair = false;
    fireEvent.click(reenviar);
    await screen.findByText(/contagem e reposição gravadas/);
    const corpos = m.posts().map((p) => p.corpo);
    expect(corpos).toHaveLength(4);
    expect(new Set(corpos).size).toBe(1);
    expect(JSON.parse(corpos[0]!)).toMatchObject({ tipo: 'confirmar', tarefa: 't-01', contado: 2, reposto: 10, base: 22 });
    expect(new Set(m.pedidos.map((p) => p.chave))).toEqual(new Set(['rio-repositor']));
  });

  it('reservar é um clique, e a recusa é mostrada', async () => {
    const m = montar({
      'GET /r-1/shelf': () => Response.json({ ...leitura, zonas: [zonaB] }),
      'POST /r-1/shelf': () => Response.json({ detail: 'Zona já reservada' }, { status: 409 }),
    }, 'area=prateleiras');
    fireEvent.click(await screen.findByRole('button', { name: 'Reservar tarefa' }));
    expect(await screen.findByText(/Recusado \(HTTP 409\): Zona já reservada/)).toBeTruthy();
    expect(JSON.parse(m.posts()[0].corpo!)).toMatchObject({ tipo: 'reservar', zona: 'B' });
  });
});

describe('analytics', () => {
  it('mostra numerador e denominador, sem amostra, e compara com a mesma escala', async () => {
    const m = montar({
      'GET /r-1/analytics': () => Response.json(analise('teste')),
      'GET /r-2/analytics': () => Response.json(analise('outra', { maximo: 40, semente: 7 })),
    }, 'area=analytics');
    expect(await screen.findAllByText('37,5% (3 de 8)')).toHaveLength(1);
    expect(screen.getAllByText('sem amostra').length).toBeGreaterThan(0);
    const cheia = () => document.querySelector('.heat svg rect[x="5.015"]')!.getAttribute('fill');
    const sozinha = cheia();
    await screen.findByRole('option', { name: 'outra' });
    fireEvent.change(screen.getByLabelText('Comparar com'), { target: { value: 'r-2' } });
    expect(await screen.findByText(/Condições diferentes: semente/)).toBeTruthy();
    expect(document.querySelectorAll('.heat')).toHaveLength(2);
    expect(cheia()).not.toBe(sozinha); // escala agora vai até 40
    expect(screen.getByText(/a mesma nas duas execuções/)).toBeTruthy();
    expect(m.posts()).toEqual([]);
    expect(new Set(m.pedidos.map((p) => p.chave))).toEqual(new Set(['rio-gestor']));
  });

  it('período vira consulta em ms; período inválido não consulta', () => {
    expect(montarConsulta({ de: '', ate: '', zona: '' })).toBe('');
    expect(montarConsulta({ de: '4', ate: '7', zona: 'B' })).toBe('?de_ms=4000&ate_ms=7000&zona=B');
    for (const [de, ate] of [['7', '7'], ['x', ''], ['', '0'], ['-1', '']]) expect(montarConsulta({ de, ate, zona: '' })).toBeNull();
  });

  it('diferenças entre execuções', () => {
    expect(diferencas(analise('a'), analise('b'))).toEqual([]);
    expect(diferencas(analise('a'), analise('b', { semente: 1 }))).toEqual(['semente']);
  });

  it('recusa taxa incoerente e resposta incompleta', () => {
    const a = analise('a');
    expect(lerAnalise(a)).not.toBeNull();
    expect(lerAnalise({ ...a, divergencia: { ...a.divergencia, total: { numerador: 0, denominador: 0, valor: 0 } } })).toBeNull();
    expect(lerAnalise({ ...a, mapa: undefined })).toBeNull();
  });

  it('CSV leva a origem em cada linha, vírgula decimal e texto que não vira fórmula', () => {
    const linhas = gerarCsv([analise('-soma'), analise('b')]).trimEnd().split('\r\n');
    const colunas = linhas[0].split(';').length;
    expect(linhas.every((l) => l.split(';').length === colunas)).toBe(true);
    expect(linhas.slice(1).every((l) => l.startsWith("r--soma;'-soma;simulado;42;") || l.startsWith('r-b;b;simulado;42;'))).toBe(true);
    expect(linhas.find((l) => l.includes('conversao;cafe'))).toMatch(/;3;8;0,375;fração$/);
    expect(linhas.find((l) => l.includes('conversao;arroz'))).toMatch(/;0;0;;fração$/);
    expect(linhas.find((l) => l.includes('diferenca_de_contagem;cafe'))).toMatch(/;-2;unidades$/);
  });

  it('faixas de cor cobrem de zero ao máximo', () => {
    expect([0, 1.4, 1.5, 9.9, 10].map((v) => faixaDe(v, 10))).toEqual([0, 0, 1, 6, 6]);
  });
});
