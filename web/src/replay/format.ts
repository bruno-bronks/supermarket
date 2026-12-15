// Formatação apenas. Valores monetários permanecem inteiros em centavos.
const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

export function formatBRL(centavos: number): string {
  if (!Number.isInteger(centavos)) throw new TypeError('valor monetário deve ser inteiro em centavos');
  return brl.format(centavos / 100);
}

export function formatClock(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 100)); // décimos de segundo
  const m = Math.floor(total / 600);
  const s = Math.floor((total % 600) / 10);
  const d = total % 10;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')},${d}`;
}

export const formatSeconds = (ms: number) =>
  `${(ms / 1000).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`;

/** Rótulos de exibição (não são preços nem regras de negócio). */
const NOMES: Record<string, string> = { cafe: 'Café', arroz: 'Arroz', leite: 'Leite' };
export const nomeProduto = (sku: string | null | undefined) => (sku ? (NOMES[sku] ?? sku) : '—');

const KIND: Record<string, string> = {
  abrir: 'Abriu a visita',
  sair: 'Saiu da loja',
  revisar: 'Revisão',
};
const MOV: Record<string, string> = {
  pegar: 'Pegou',
  devolver: 'Devolveu',
  ignorar: 'Ignorado',
  conflito: 'Conflito câmera × balança',
};

export function describeEvent(kind: string, sku: string | null, movimento: string | null): string {
  if (kind === 'observar' || kind === 'revisar') return `${MOV[movimento ?? ''] ?? kind} ${nomeProduto(sku).toLowerCase()}`;
  return KIND[kind] ?? kind;
}
