import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import App from './App';
import { loadReplay } from './data';
import { ReplayError } from './replay/types';

const nbsp = (s: string) => s.replace(/ /g, ' ');

describe('App • S1 somente leitura', () => {
  const fetchSpy = vi.fn();
  const xhrSpy = vi.fn();
  beforeEach(() => {
    window.history.pushState({}, '', '/?webgl=0');
    vi.stubGlobal('fetch', fetchSpy);
    vi.stubGlobal('XMLHttpRequest', xhrSpy);
    vi.stubGlobal('WebSocket', xhrSpy);
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    fetchSpy.mockReset();
    xhrSpy.mockReset();
  });

  it('sem WebGL mostra aviso e a tabela completa', () => {
    render(<App data={loadReplay()} />);
    expect(screen.getByText(/cena 3d indisponível/i)).toBeTruthy();
    expect(screen.getAllByRole('row')).toHaveLength(11);
  });

  it('navega pelos cinco eventos sem nenhuma requisição', () => {
    render(<App data={loadReplay()} />);
    const total = () => nbsp(screen.getByTestId('cart-total').textContent!);
    const next = screen.getByRole('button', { name: /próximo evento/i });
    const vistos = [total()];
    for (let i = 0; i < 4; i++) {
      act(() => fireEvent.click(next));
      vistos.push(total());
    }
    expect(vistos).toEqual(['R$ 0,00', 'R$ 24,90', 'R$ 0,00', 'R$ 29,90', 'R$ 29,90']);
    expect(screen.getByTestId('cart-status').textContent).toMatch(/Encerrada/);
    expect(screen.getByRole('region', { name: /resumo da compra simulada/i })).toBeTruthy();
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(xhrSpy).not.toHaveBeenCalled();
  });

  it('reinício redefine posição, total e seleção', () => {
    render(<App data={loadReplay()} />);
    act(() => fireEvent.click(screen.getByRole('button', { name: 'A • Café' })));
    for (let i = 0; i < 3; i++) act(() => fireEvent.click(screen.getByRole('button', { name: /próximo evento/i })));
    expect(nbsp(screen.getByTestId('cart-total').textContent!)).toBe('R$ 29,90');
    act(() => fireEvent.click(screen.getByRole('button', { name: /reiniciar/i })));
    expect((screen.getByLabelText(/linha do tempo/i) as HTMLInputElement).value).toBe('0');
    expect(nbsp(screen.getByTestId('cart-total').textContent!)).toBe('R$ 0,00');
    expect(screen.getByRole('button', { name: 'A • Café' }).getAttribute('aria-pressed')).toBe('false');
    const detalhe = screen.getByRole('region', { name: /detalhe/i });
    expect(within(detalhe).getByText(/selecione/i)).toBeTruthy();
  });

  it('atalhos de teclado avançam por evento', () => {
    render(<App data={loadReplay()} />);
    act(() => fireEvent.keyDown(document.body, { key: 'ArrowRight' }));
    expect(nbsp(screen.getByTestId('cart-total').textContent!)).toBe('R$ 24,90');
    act(() => fireEvent.keyDown(document.body, { key: 'ArrowLeft' }));
    expect(nbsp(screen.getByTestId('cart-total').textContent!)).toBe('R$ 0,00');
  });

  it('erro de validação mostra arquivo, índice e motivo e não reproduz', () => {
    render(<App data={{ ok: false, error: new ReplayError('examples/replay.json', 4, 'tempo regressivo') }} />);
    const alert = screen.getByRole('alert');
    expect(alert.textContent).toMatch(/examples\/replay\.json/);
    expect(alert.textContent).toMatch(/4/);
    expect(alert.textContent).toMatch(/tempo regressivo/);
    expect(screen.queryByRole('button', { name: /reproduzir/i })).toBeNull();
  });
});
