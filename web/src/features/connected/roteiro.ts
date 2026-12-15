// Roteiro do simulador conectado. O trajeto e as observações vêm de
// examples/visita.json; IDs, sessão e sequência do arquivo são descartados,
// porque cada execução com escrita precisa dos seus próprios.
import visitaRaw from '../../../../examples/visita.json';
import type { Frame, Movimento, ReplayEvent, Store, VisitState } from '../../replay/types';

export type Observacao = { kind: 'observar'; sku: string; camera: Movimento; balanca: Movimento; confianca: number };
export type Acao = { kind: 'abrir' } | { kind: 'sair' } | Observacao;
export interface Passo {
  t_ms: number;
  xz: [number, number];
  zona?: Frame['zona'];
  acao?: Acao;
}

export type CenarioId = 'divergencia' | 'confianca' | 'padrao';
export const CENARIOS: Record<CenarioId, { nome: string; descricao: string }> = {
  divergencia: {
    nome: 'Câmera e balança divergem',
    descricao: 'Na devolução do café a câmera vê “devolver” e a balança indica “pegar”. A API exige revisão.',
  },
  confianca: {
    nome: 'Confiança baixa',
    descricao: 'A retirada do arroz chega com confiança 0,90, abaixo de 0,95. A API exige revisão.',
  },
  padrao: { nome: 'Sem pendência', descricao: 'Mesma visita do replay, gravada na API com IDs novos.' },
};

const visita = visitaRaw as unknown as (Omit<Passo, 'acao'> & { evento?: ReplayEvent })[];

function acaoDe(ev: ReplayEvent): Acao {
  if (ev.kind === 'abrir' || ev.kind === 'sair') return { kind: ev.kind };
  const { sku, camera, balanca, confianca } = ev;
  if (ev.kind !== 'observar' || !sku || !camera || !balanca || confianca == null)
    throw new Error(`examples/visita.json: evento ${ev.id} não serve de roteiro`);
  return { kind: 'observar', sku, camera, balanca, confianca };
}

export function criarRoteiro(cenario: CenarioId): Passo[] {
  return visita.map(({ t_ms, xz, zona, evento }) => {
    const acao = evento && acaoDe(evento);
    if (acao?.kind === 'observar') {
      if (cenario === 'divergencia' && acao.camera === 'devolver') acao.balanca = 'pegar';
      if (cenario === 'confianca' && acao.sku === 'arroz') acao.confianca = 0.9;
    }
    return { t_ms, xz, ...(zona && { zona }), ...(acao && { acao }) };
  });
}

/** Prefixo curto e exclusivo: s2-xxxxxxxxxx, dentro do padrão de nomes do contrato. */
export function novoRunId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(10));
  return `s2-${Array.from(bytes, (b) => (b % 36).toString(36)).join('')}`;
}

export const ESTADO_VAZIO: VisitState = { seq: 0, cart: {}, pending: null, closed: false, total_centavos: 0 };

/**
 * Saldo de prateleira projetado: planta menos carrinho confirmado desta execução,
 * a mesma regra de replay_twin.py. A API v0.2 não guarda estoque.
 */
export function estoqueProjetado(store: Store, cart: VisitState['cart']): Record<string, number> {
  return Object.fromEntries(
    store.gondolas.flatMap((g) => (g.sku && g.estoque !== null ? [[g.sku, g.estoque - (cart[g.sku] ?? 0)]] : [])),
  );
}

/**
 * Quadros para a cena até o passo `ate`. O evento só aparece no quadro depois
 * de confirmado; antes disso o avatar apenas caminha até a zona.
 */
export function quadrosDaCena(
  roteiro: readonly Passo[],
  ate: number,
  confirmados: ReadonlyMap<number, { evento: ReplayEvent; estado: VisitState }>,
  store: Store,
): Frame[] {
  let estado = ESTADO_VAZIO;
  return roteiro.slice(0, ate + 1).map((p, i) => {
    const c = confirmados.get(i);
    if (c) estado = c.estado;
    return {
      t_ms: p.t_ms,
      xz: p.xz,
      ...(p.zona && { zona: p.zona }),
      ...(c && { evento: c.evento }),
      estado,
      estoque: estoqueProjetado(store, estado.cart),
    };
  });
}
