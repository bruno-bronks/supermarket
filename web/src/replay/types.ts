// Tipos do replay sintético S1 (somente leitura).
// Espelham contracts/twin/frame.schema.json e contracts/event.json sem estendê-los.

export type Inventory = Record<string, number>;

export type EventKind = 'abrir' | 'observar' | 'revisar' | 'sair';
export type Movimento = 'pegar' | 'devolver';

export interface ReplayEvent {
  id: string;
  session: string;
  seq: number;
  kind: EventKind;
  sku?: string | null;
  camera?: Movimento | null;
  balanca?: Movimento | null;
  confianca?: number | null;
  decisao?: 'pegar' | 'devolver' | 'ignorar' | null;
}

export interface VisitState {
  seq: number;
  cart: Inventory;
  pending: Record<string, unknown> | null;
  closed: boolean;
  total_centavos: number;
}

export interface Frame {
  t_ms: number;
  xz: [number, number];
  zona?: 'A' | 'B' | 'M';
  evento?: ReplayEvent;
  estado: VisitState;
  estoque: Inventory;
}

export interface Gondola {
  id: 'A' | 'B' | 'M' | string;
  centro: [number, number];
  largura: number;
  profundidade: number;
  sku: string | null;
  estoque: number | null;
  minimo: number | null;
  peso_g: number | null;
}

export interface Store {
  id: string;
  versao: number;
  unidade: string;
  largura: number;
  profundidade: number;
  entrada: [number, number];
  saida: [number, number];
  gondolas: Gondola[];
  cameras: { id: string; xyz: [number, number, number] }[];
}

export interface FunnelRow {
  sku: string;
  sessoes_com_retirada: number;
  retiradas: number;
  devolucoes: number;
  sessoes_com_compra_simulada: number;
  conversao: number | null;
}

export interface Replay {
  loja: Store;
  frames: Frame[];
  indicadores?: { funil: FunnelRow[]; sugestoes: unknown[] };
}

export class ReplayError extends Error {
  constructor(
    public readonly arquivo: string,
    public readonly indice: number | null,
    public readonly motivo: string,
  ) {
    super(`${arquivo}${indice === null ? '' : ` • quadro ${indice}`}: ${motivo}`);
    this.name = 'ReplayError';
  }
}
