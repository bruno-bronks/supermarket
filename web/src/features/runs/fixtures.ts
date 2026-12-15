// Execução mínima de teste: dois clientes disputam o último arroz.
import lojaRaw from '../../../../examples/loja.json';
import type { VisitState } from '../../replay/types';
import type { Estoque, Ponto, Registro, RegistroVisita, Snapshot } from './contrato';

const est = (arroz: number, contagem: 'confirmada' | 'incerta' = 'confirmada'): Estoque => ({
  cafe: { saldo: 20, contagem: 'confirmada' }, arroz: { saldo: arroz, contagem },
});
const v = (seq: number, p: Partial<VisitState> = {}): VisitState => ({ seq, cart: {}, pending: null, closed: false, total_centavos: 0, ...p });
const com = { cart: { arroz: 1 }, total_centavos: 2990 };
const pegar = { kind: 'observar', sku: 'arroz', camera: 'pegar', balanca: 'pegar', confianca: 0.99 } as const;
const pending = { id: 'c002-2', sku: 'arroz', camera: 'pegar', balanca: 'pegar', confianca: 0.99, motivo: 'sem_saldo' };

const linhas: [string, number, object, Ponto[] | null, VisitState, Estoque][] = [
  ['c001', 1, { kind: 'abrir' }, [[0, 1, 8]], v(1), est(1)],
  ['c002', 1, { kind: 'abrir' }, [[1000, 1, 8]], v(1), est(1)],
  ['c001', 2, pegar, [[0, 1, 8], [4000, 5, 7], [6000, 5, 4]], v(2, com), est(0)],
  ['c002', 2, pegar, [[1000, 1, 8], [5000, 5, 7], [7000, 5, 5]], v(2, { pending }), est(0, 'incerta')],
  ['c002', 3, { kind: 'revisar', decisao: 'ignorar' }, null, v(3), est(0, 'incerta')],
  ['c001', 3, { kind: 'sair' }, [[6000, 5, 4], [12000, 11, 8]], v(3, { ...com, closed: true }), est(0, 'incerta')],
  ['c002', 4, { kind: 'sair' }, [[7000, 5, 5], [13000, 11, 8]], v(4, { closed: true }), est(0, 'incerta')],
];
export const REGISTROS: RegistroVisita[] = linhas.map(([session, seq, e, caminho, estado, estoque], i) => ({
  cursor: i + 1,
  perfil: caminho ? 'edge' : 'revisor',
  evento: { id: `${session}-${seq}`, session, seq, ...e } as RegistroVisita['evento'],
  quadro: caminho && { zona: 'sku' in e ? 'B' : null, caminho },
  estado,
  estoque,
}));

export const snapshotEm = (n: number, situacao: Snapshot['situacao'] = 'aberta'): Snapshot => ({
  run_id: 'r-1', id: 'teste', situacao, semente: 42, cursor: n, parametros: { clientes: 2 }, motor_versao: '1.0.0',
  planta: lojaRaw as unknown as Snapshot['planta'], estoque_inicial: { cafe: 20, arroz: 1 },
  estoque: n ? REGISTROS[n - 1].estoque : est(1),
  sessoes: Object.fromEntries(REGISTROS.slice(0, n).map((r) => [r.evento.session, r.estado])),
  resumo: 'sha256:abc',
});

export const msg = (r: Registro) => `id: ${r.cursor}\nevent: registro\ndata: ${JSON.stringify(r)}\n\n`;
export const FIM = 'event: fim\ndata: {"cursor":7}\n\n';
/** Stream que entrega os textos e termina, cai ou fica aberto. */
export function sse(textos: string[], final: 'fecha' | 'cai' | 'aberto' = 'fecha', sinal?: AbortSignal | null): Response {
  const fila = textos.map((t) => new TextEncoder().encode(t));
  const corpo = new ReadableStream<Uint8Array>({
    start: (c) => sinal?.addEventListener('abort', () => { try { c.error(new Error('abort')); } catch { /* já encerrado */ } }),
    pull(c) {
      const p = fila.shift();
      if (p) c.enqueue(p);
      else if (final === 'fecha') c.close();
      else if (final === 'cai') c.error(new TypeError('rede'));
      else return new Promise(() => {});
    },
  });
  return new Response(corpo, { headers: { 'Content-Type': 'text/event-stream; charset=utf-8' } });
}
