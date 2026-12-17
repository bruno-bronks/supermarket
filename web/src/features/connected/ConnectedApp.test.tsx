import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { loadReplay } from '../../data';
import { Root } from '../../Root';
import { RetailApi } from '../../services/retailApi';
import { ConnectedApp } from './ConnectedApp';
import { ControleExecucao } from './execucao';

const dados = loadReplay();
if (!dados.ok) throw dados.error;
const loja = dados.replay.loja;
const PEND = { id: 'run-3', sku: 'cafe', camera: 'devolver', balanca: 'pegar', confianca: 0.99 };
const e = (seq: number, cafe: number, p = {}) => ({ seq, cart: { cafe }, pending: null, closed: false, total_centavos: cafe * 2490, ...p });
const clicar = (nome: RegExp | string) => fireEvent.click(screen.getByRole('button', { name: nome }));
const situacao = (texto: RegExp) => waitFor(() => expect(screen.getByTestId('situacao').textContent).toMatch(texto));

beforeEach(() => {
  window.history.pushState({}, '', '/?webgl=0');
  vi.stubGlobal('matchMedia', () => ({ matches: true })); // sem animação: passos imediatos
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('modo conectado', () => {
  it('automático para na pendência e só a ação do revisor libera a visita', async () => {
    const fila: unknown[] = [
      { duplicado: false, estado: e(1, 0) }, { duplicado: false, estado: e(2, 1) }, { duplicado: false, estado: e(3, 1, { pending: PEND }) },
      e(3, 1, { pending: PEND }), { duplicado: false, estado: e(4, 0) }, { duplicado: false, estado: e(5, 0) },
      { duplicado: false, estado: e(6, 0, { closed: true }) },
      { funil: [{ sku: 'leite', sessoes_com_retirada: 0, retiradas: 0, devolucoes: 0, sessoes_com_compra_simulada: 0, conversao: null }], sugestoes: [] },
    ];
    const buscar = vi.fn(async () => new Response(JSON.stringify(fila.shift())));
    render(<ConnectedApp store={loja} controle={new ControleExecucao(new RetailApi({ fetch: buscar as unknown as typeof fetch }), () => 'run')} />);
    clicar('Nova execução');
    expect(buscar).not.toHaveBeenCalled();
    clicar('Automático');
    await situacao(/aguardando revisão/i);
    expect(buscar).toHaveBeenCalledTimes(3);
    expect(screen.getByTestId('cart-status').textContent).toMatch(/pendência/i);
    expect(screen.queryByRole('button', { name: /confirmar devolução/i })).toBeNull();

    clicar('Consultar evidência');
    fireEvent.click(await screen.findByRole('button', { name: 'Confirmar devolução' }));
    await situacao(/pronta/i);
    expect(buscar).toHaveBeenCalledTimes(5); // o automático não retoma sozinho
    clicar('Automático');
    await situacao(/encerrada/i);
    expect(await screen.findByText('sem amostra')).toBeTruthy();
    expect(buscar).toHaveBeenCalledTimes(8);
  });

  it('alternar para o simulador não grava nada e o replay segue sem rede', async () => {
    const rede = vi.fn(async () => Response.json({ modo: 'laboratorio' }));
    vi.stubGlobal('fetch', rede);
    render(<Root data={dados} />);
    expect(screen.getByText(/somente leitura/i)).toBeTruthy();
    clicar('Simulador conectado');
    await screen.findByText(/grava na API local/i);
    expect(location.search).toContain('modo=conectado');
    clicar('Replay V01');
    expect(screen.getByText(/somente leitura/i)).toBeTruthy();
    expect(location.search).not.toContain('modo');
    // Uma leitura do modo de acesso, e nenhum comando.
    expect(rede.mock.calls).toEqual([['/v1/auth/session', { cache: 'no-store' }]]);
  });
});

it('leitura de baixa confiança não é descrita como retirada', async () => {
  const pending = { id: 'run-1', sku: 'arroz' };
  const { TabelaComandos } = await import('./paineis');
  const { criarRoteiro } = await import('./roteiro');
  const evento = { id: 'run-1', session: 'run', seq: 4, kind: 'observar', sku: 'arroz', camera: 'pegar', balanca: 'pegar', confianca: 0.9 } as const;
  const estado = e(4, 0, { pending });
  render(<TabelaComandos x={{
    runId: 'run', cenario: 'confianca', roteiro: criarRoteiro('confianca'), situacao: 'revisao', estado, proximoPasso: 9, passoAtual: 6, comando: null,
    tentativa: 0, evidencia: null, consultando: false, mensagem: '',
    registros: [{ evento, perfil: 'edge', passo: 6, tentativas: 1, duplicado: false, estado }],
  }} />);
  expect(screen.getByText('Leitura com baixa confiança: arroz')).toBeTruthy();
  expect(screen.queryByText(/pegou/i)).toBeNull();
});
