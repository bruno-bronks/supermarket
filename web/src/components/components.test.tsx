import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import replayRaw from '../../../examples/replay.json';
import lojaRaw from '../../../examples/loja.json';
import { parseReplay, parseStore } from '../replay/reader';
import { frameIndexAt } from '../replay/clock';
import { VisitCart } from './VisitCart';
import { ShelfInspector } from './ShelfInspector';
import { AccessibleReplay } from './AccessibleReplay';
import { SummaryPanel } from './SummaryPanel';

const store = parseStore(lojaRaw, 'loja.json');
const replay = parseReplay(replayRaw, store, 'replay.json');
const { frames } = replay;
const at = (t: number) => frames[frameIndexAt(frames, t)];
const nbsp = (s: string) => s.replace(/ /g, ' ');

afterEach(cleanup);

describe('DT03 • cinco estados do carrinho', () => {
  it.each([
    [0, 'R$ 0,00', [], 'Aberta'],
    [5000, 'R$ 24,90', ['Café 1'], 'Aberta'],
    [8500, 'R$ 0,00', [], 'Aberta'],
    [17500, 'R$ 29,90', ['Arroz 1'], 'Aberta'],
    [27500, 'R$ 29,90', ['Arroz 1'], 'Encerrada'],
  ])('t=%i ms → total %s, itens %j, visita %s', (t, total, itens, situacao) => {
    render(<VisitCart frame={at(t)} />);
    const region = screen.getByRole('region', { name: /carrinho/i });
    expect(nbsp(within(region).getByTestId('cart-total').textContent!)).toBe(total);
    const rows = within(region).queryAllByRole('listitem').map((li) => li.textContent!.replace(/\s+/g, ' ').trim());
    expect(rows).toEqual(itens);
    expect(within(region).getByTestId('cart-status').textContent).toContain(situacao);
    if (itens.length === 0) expect(within(region).getByText(/carrinho vazio/i)).toBeTruthy();
  });

  it('oculta quantidade zero sem perder o histórico na visita', () => {
    render(<ShelfInspector selection="V01" frames={frames} t={8500} store={store} />);
    const panel = screen.getByRole('region', { name: /detalhe/i });
    expect(within(panel).queryByText(/café 0/i)).toBeNull();
    expect(within(panel).getByText(/devolveu café/i)).toBeTruthy();
  });
});

describe('DT03 • inspetor', () => {
  it('A antes do primeiro movimento mostra “sem movimentação”', () => {
    render(<ShelfInspector selection="A" frames={frames} t={4999} store={store} />);
    const panel = screen.getByRole('region', { name: /detalhe/i });
    expect(panel.textContent).toMatch(/cafe/);
    expect(panel.textContent).toMatch(/Saldo\s*20/);
    expect(panel.textContent).toMatch(/Mínimo\s*5/);
    expect(panel.textContent).toMatch(/sem movimentação/i);
  });

  it('B após a retirada mostra saldo 11 e o último movimento', () => {
    render(<ShelfInspector selection="B" frames={frames} t={20000} store={store} />);
    const panel = screen.getByRole('region', { name: /detalhe/i });
    expect(panel.textContent).toMatch(/Saldo\s*11/);
    expect(panel.textContent).toMatch(/Pegou arroz/i);
  });

  it('M mostra “sem contagem” e nenhum alerta de ruptura', () => {
    render(<ShelfInspector selection="M" frames={frames} t={27500} store={store} />);
    const panel = screen.getByRole('region', { name: /detalhe/i });
    expect(panel.textContent).toMatch(/sem contagem/i);
    expect(panel.textContent).not.toMatch(/ruptura/i);
    expect(panel.textContent).not.toMatch(/Saldo\s*0/);
  });
});

describe('DT03 • tabela acessível e resumo', () => {
  it('lista os dez quadros e marca o atual', () => {
    render(<AccessibleReplay frames={frames} t={8500} onSeek={() => {}} />);
    const table = screen.getByRole('table');
    const rows = within(table).getAllByRole('row');
    expect(rows).toHaveLength(11);
    expect(rows[4].getAttribute('aria-current')).toBe('true');
    expect(nbsp(rows[3].textContent!)).toContain('R$ 24,90');
  });

  it('oculta indicadores antes do encerramento', () => {
    const { container } = render(<SummaryPanel frames={frames} t={26000} replay={replay} />);
    expect(container.textContent).toBe('');
  });

  it('resumo final com devoluções e sem pagamento real', () => {
    render(<SummaryPanel frames={frames} t={27500} replay={replay} />);
    const s = screen.getByRole('region', { name: /resumo/i });
    expect(nbsp(s.textContent!)).toContain('R$ 29,90');
    expect(s.textContent).toMatch(/Devoluções\s*1/);
    expect(s.textContent).toMatch(/nenhum pagamento/i);
    expect(s.textContent).not.toMatch(/pagamento (aprovado|realizado com sucesso)/i);
  });
});
