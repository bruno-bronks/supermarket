import { afterEach, beforeEach, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { RetailApi } from '../../services/retailApi';
import { FIM, msg, REGISTROS, snapshotEm, sse } from './fixtures';
import { RunsApp } from './RunsApp';

beforeEach(() => window.history.pushState({}, '', '/?modo=clientes&webgl=0'));
afterEach(cleanup);

function api(stream: (i: RequestInit) => Response, lista = [snapshotEm(4)]) {
  const posts: string[] = [];
  let encerrada = false;
  const buscar = async (url: string, i: RequestInit) => {
    if (url.endsWith('/stream')) return stream(i);
    if (i.method === 'POST') { posts.push(i.body as string); return Response.json({}); }
    if (url.endsWith('/v1/runs')) return Response.json(lista);
    const s = encerrada ? snapshotEm(7, 'encerrada') : snapshotEm(0);
    encerrada = true;
    return Response.json(s);
  };
  return { posts, api: new RetailApi({ fetch: buscar as unknown as typeof fetch }) };
}
const botao = (name: string | RegExp) => screen.getByRole('button', { name }) as HTMLButtonElement;

it('lista vazia ensina a iniciar pelo terminal', async () => {
  render(<RunsApp api={api(() => sse([]), []).api} />);
  expect(await screen.findByText(/nenhuma execução/i)).toBeTruthy();
  expect(screen.getByText(/-m simulator/)).toBeTruthy();
});

it('pendência sem saldo: retirada bloqueada, decisão só por clique', async () => {
  const a = api((i) => sse(REGISTROS.slice(0, 4).map(msg), 'aberto', i.signal));
  render(<RunsApp api={a.api} />);
  fireEvent.click(await screen.findByRole('button', { name: 'teste' }));
  expect(location.search).toContain('execucao=r-1');
  expect(await screen.findByText('Retirada com prateleira sem saldo')).toBeTruthy();
  expect(botao('Confirmar retirada').disabled).toBe(true);
  expect(botao('Confirmar devolução').disabled).toBe(true);
  expect(a.posts).toEqual([]);
  expect(botao('Ignorar leitura').disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('Justificativa'), { target: { value: 'leitura_invalida' } });
  expect(botao('Confirmar retirada').disabled).toBe(true);
  fireEvent.click(botao('Ignorar leitura'));
  await waitFor(() => expect(a.posts).toHaveLength(1));
});

it('tabelas seguem o relógio da cena', async () => {
  window.history.pushState({}, '', '/?modo=clientes&webgl=0&execucao=r-1');
  render(<RunsApp api={api(() => sse([...REGISTROS.map(msg), FIM])).api} />);
  await waitFor(() => expect(screen.getByTestId('conexao').textContent).toMatch(/Encerrada/));
  const linha = screen.getByLabelText('Instante da cena');
  fireEvent.change(linha, { target: { value: '500' } });
  expect(screen.getByTestId('saldo-B').textContent).toBe('1');
  fireEvent.click(botao('Ir para o mais recente'));
  expect(screen.getByTestId('saldo-B').textContent).toMatch(/^0 .*incerta/);
  expect(screen.getByTestId('saldo-M').textContent).toBe('sem contagem');
  expect(screen.getAllByText('✔ Encerrada')).toHaveLength(2);
  expect(screen.getByText(/confere com o estado final/)).toBeTruthy();
});
