import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { RetailApi } from '../../services/retailApi';
import { snapshotEm } from '../runs/fixtures';
import { lerResposta, type Resposta } from './contrato';
import { OperacoesApp } from './OperacoesApp';

const resposta = (p: Partial<Resposta> = {}): Resposta => ({
  situacao: 'respondida', classe: null, texto: 'Café: conversão 37,5%, 3 de 8.', avisos: ['Dados simulados.'],
  leituras: [{
    ferramenta: 'consultar_funil', argumentos: { sku: 'cafe' }, run_id: 'r-1', cursor: 22, lida_em: '2026-12-16T16:21:00Z', regra: '1.1.0',
    valores: [{ nome: 'conversao', sku: 'cafe', numerador: 3, denominador: 8, valor: 0.375 }, { nome: 'desistencia', sku: 'cafe', numerador: 0, denominador: 0, valor: null }],
  }],
  custo: { leituras: 1, duracao_ms: 60, tokens: 0, gasto_centavos: 0 }, ...p,
});

function montar(responder: () => Response) {
  window.history.pushState({}, '', '/?modo=operacoes&execucao=r-1&area=assistente');
  const posts: { rota: string; chave: string; corpo: Record<string, unknown> }[] = [];
  const buscar = async (url: string, i: RequestInit) => {
    if (i.method === 'GET') return Response.json([{ ...snapshotEm(4), run_id: 'r-1', id: 'primeira' }, { ...snapshotEm(4), run_id: 'r-2', id: 'outra' }]);
    posts.push({ rota: url, chave: (i.headers as Record<string, string>)['X-Demo-Key'], corpo: JSON.parse(i.body as string) });
    return responder();
  };
  render(<OperacoesApp api={new RetailApi({ fetch: buscar as unknown as typeof fetch, esperar: async () => {} })} />);
  return posts;
}
const perguntar = (texto: string) => {
  fireEvent.change(screen.getByLabelText('Pergunta'), { target: { value: texto } });
  fireEvent.click(screen.getByRole('button', { name: 'Perguntar' }));
};
afterEach(cleanup);

describe('assistente', () => {
  it('envia só com ação, usa o perfil gestor e mostra a origem dos números', async () => {
    const posts = montar(() => Response.json(resposta()));
    await screen.findByRole('option', { name: 'outra' });
    expect(posts).toEqual([]);
    expect((screen.getByRole('button', { name: 'Perguntar' }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Comparar com'), { target: { value: 'r-2' } });
    perguntar('Qual a conversão do café?');
    await screen.findByText('Café: conversão 37,5%, 3 de 8.');
    expect(posts).toEqual([{ rota: '/v1/assistant', chave: 'rio-gestor', corpo: { pergunta: 'Qual a conversão do café?', run_id: 'r-1', comparar_com: 'r-2' } }]);
    expect(screen.getByText(/cursor 22/).textContent).toContain('regra 1.1.0');
    expect(screen.getByText('3 de 8')).toBeTruthy();
    expect(screen.getByText('sem amostra')).toBeTruthy();
    expect(screen.getByText(/60 ms • gasto externo R\$ 0,00/)).toBeTruthy();
    expect(screen.getByText('primeira, comparação com outra', { exact: false })).toBeTruthy();
  });

  it('caso 6: com a API fora do ar, mostra a última resposta ou a ausência de resultado', async () => {
    let fora = true;
    montar(() => (fora ? Response.json({}, { status: 503 }) : Response.json(resposta())));
    perguntar('Qual a conversão do café?');
    expect((await screen.findByRole('alert')).textContent).toContain('Ainda não há nenhum resultado');
    expect((screen.getByLabelText('Pergunta') as HTMLInputElement).value).toBe('Qual a conversão do café?'); // a pergunta não se perde
    fora = false;
    fireEvent.click(screen.getByRole('button', { name: 'Perguntar' }));
    await screen.findByText('Café: conversão 37,5%, 3 de 8.');
    expect(screen.queryByRole('alert')).toBeNull();
    fora = true;
    perguntar('E o arroz?');
    expect((await screen.findByRole('alert')).textContent).toMatch(/última resposta obtida é das \d\d:\d\d:\d\d e pode estar atrasada/);
    expect(screen.getByText('Café: conversão 37,5%, 3 de 8.')).toBeTruthy();
  });

  it('pergunta e resposta são texto, nunca HTML', async () => {
    montar(() => Response.json(resposta({ situacao: 'recusada', classe: 'alteracao', texto: '<img src=x onerror=alert(1)> [x](http://mal)', leituras: [], avisos: [] })));
    perguntar('<script>alert(1)</script>');
    await screen.findByText('<img src=x onerror=alert(1)> [x](http://mal)');
    expect(screen.getByText('<script>alert(1)</script>')).toBeTruthy();
    expect(document.querySelector('.as-lista img, .as-lista script, .as-lista a')).toBeNull();
    expect(screen.getByText('Recusada')).toBeTruthy();
  });

  it('as respostas continuam ao trocar de área, e saem ao recarregar', async () => {
    montar(() => Response.json(resposta()));
    fireEvent.click(screen.getByRole('button', { name: 'Compare as duas execuções' }));
    await screen.findByText('Café: conversão 37,5%, 3 de 8.');
    fireEvent.click(screen.getByRole('button', { name: 'Prateleiras' }));
    await waitFor(() => expect(screen.queryByText('Café: conversão 37,5%, 3 de 8.')).toBeNull());
    fireEvent.click(screen.getByRole('button', { name: 'Assistente' }));
    expect(screen.getByText('Café: conversão 37,5%, 3 de 8.')).toBeTruthy();
    expect(localStorage.length + sessionStorage.length).toBe(0);
  });

  it('recusa resposta fora do contrato', () => {
    expect(lerResposta(resposta())).not.toBeNull();
    for (const ruim of [{ ...resposta(), situacao: 'ok' }, { ...resposta(), texto: 3 }, { ...resposta(), custo: undefined }, { ...resposta(), leituras: [{}] }])
      expect(lerResposta(ruim)).toBeNull();
  });
});
