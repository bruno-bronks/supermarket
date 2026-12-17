// Sessão do modo piloto (S7A). O navegador nunca vê o token: só um cookie HttpOnly, enviado sozinho.
// O papel daqui serve para montar a tela. Quem decide o acesso é a API, a cada chamada.
export type Papel = 'gestor' | 'revisor' | 'repositor' | 'administrador' | 'aprovador';
export const AREAS = { operacao: 'Operação', privacidade: 'Privacidade', qualidade: 'Qualidade' } as const;
export type Area = keyof typeof AREAS;
export interface Vinculo {
  id: string;
  loja: string;
  papel: Papel;
  area: Area | null;
}
export type Sessao =
  | { modo: 'laboratorio' }
  | { modo: 'piloto'; teste: boolean; autenticado: false }
  | { modo: 'piloto'; teste: boolean; autenticado: true; pessoa: { id: string; nome: string; email: string }; vinculos: Vinculo[]; ativo: string | null; expira_em: number };

export const LABORATORIO: Sessao = { modo: 'laboratorio' };
/** Emitido quando a API recusa por falta de sessão. */
export const SESSAO_MUDOU = 'retail-sessao';
const USO_RECENTE_MS = 60_000;

let atual: Sessao = LABORATORIO;
let ultimoUso = 0;

export const definirSessao = (s: Sessao) => void (atual = s);
export const emPiloto = () => atual.modo === 'piloto';
export const vinculoAtivo = (s: Sessao = atual): Vinculo | null =>
  s.modo === 'piloto' && s.autenticado ? (s.vinculos.find((v) => v.id === s.ativo) ?? null) : null;

/** As telas se atualizam sozinhas; só toque ou tecla conta como uso da sessão. */
export function observarUso() {
  const usar = () => void (ultimoUso = Date.now());
  addEventListener('pointerdown', usar);
  addEventListener('keydown', usar);
  return () => {
    removeEventListener('pointerdown', usar);
    removeEventListener('keydown', usar);
  };
}
export const usoRecente = () => Date.now() - ultimoUso < USO_RECENTE_MS;

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);

export function lerSessao(v: unknown): Sessao | null {
  if (!isObj(v)) return null;
  if (v.modo === 'laboratorio') return LABORATORIO;
  if (v.modo !== 'piloto' || typeof v.teste !== 'boolean') return null;
  if (v.autenticado === false) return { modo: 'piloto', teste: v.teste, autenticado: false };
  const ok =
    v.autenticado === true && isObj(v.pessoa) && typeof v.pessoa.id === 'string' && typeof v.expira_em === 'number' &&
    Array.isArray(v.vinculos) && v.vinculos.every((x) => isObj(x) && typeof x.id === 'string' && typeof x.loja === 'string' && typeof x.papel === 'string');
  return ok ? (v as unknown as Sessao) : null;
}
