// Tipos e conferência das respostas de /v1/runs (docs/twin/09-contrato-s3.md e 10-contrato-s4.md).
import type { ReplayEvent, Store, VisitState } from '../../replay/types';
import { lerEstado, type Perfil } from '../../services/retailApi';

export type Motivo = 'divergencia' | 'sinal_unico' | 'confianca' | 'sem_saldo';
export type Estoque = Record<string, { saldo: number; contagem: 'confirmada' | 'incerta' }>;
export type Ponto = [t_ms: number, x: number, z: number];

export interface ResumoExecucao {
  run_id: string;
  id: string;
  situacao: 'aberta' | 'encerrada';
  semente: number;
  cursor: number;
  parametros: { clientes: number };
  pausa?: 'execucao' | 'visita';
}
export interface Snapshot extends ResumoExecucao {
  motor_versao: string;
  planta: Store;
  estoque_inicial: Record<string, number>;
  estoque: Estoque;
  sessoes: Record<string, VisitState>;
  resumo: string;
}
export interface RegistroVisita {
  cursor: number;
  perfil: Perfil;
  operacao?: undefined;
  evento: ReplayEvent;
  quadro: { zona: 'A' | 'B' | 'M' | null; caminho: Ponto[] } | null;
  estado: VisitState;
  estoque: Estoque;
}
/** Tarefa de prateleira: muda estoque, nunca uma visita. */
export interface RegistroOperacao {
  cursor: number;
  perfil: Perfil;
  evento?: undefined;
  operacao: { id: string; tipo: 'reservar' | 'liberar' | 'confirmar'; zona: string; sku: string; contado?: number; reposto?: number; base?: number; diferenca?: number };
  estoque: Estoque;
}
export type Registro = RegistroVisita | RegistroOperacao;

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const inteiro = (v: unknown) => Number.isInteger(v) && (v as number) >= 0;
const ehEstoque = (v: unknown): v is Estoque =>
  isObj(v) && Object.values(v).every((e) => isObj(e) && inteiro(e.saldo) && (e.contagem === 'confirmada' || e.contagem === 'incerta'));
const ehResumo = (v: unknown): boolean =>
  isObj(v) && typeof v.run_id === 'string' && typeof v.id === 'string' && inteiro(v.cursor) && inteiro(v.semente) &&
  (v.situacao === 'aberta' || v.situacao === 'encerrada') && isObj(v.parametros) && inteiro(v.parametros.clientes);

export const lerLista = (v: unknown): ResumoExecucao[] | null =>
  Array.isArray(v) && v.every(ehResumo) ? (v as ResumoExecucao[]) : null;

export const lerSnapshot = (v: unknown): Snapshot | null =>
  ehResumo(v) && isObj(v) && isObj(v.planta) && Array.isArray(v.planta.gondolas) && ehEstoque(v.estoque) &&
  isObj(v.sessoes) && Object.values(v.sessoes).every((s) => lerEstado(s)) && typeof v.resumo === 'string'
    ? (v as unknown as Snapshot)
    : null;

export function lerRegistro(v: unknown): Registro | null {
  if (isObj(v) && isObj(v.operacao)) {
    const o = v.operacao;
    const ok = inteiro(v.cursor) && ehEstoque(v.estoque) && typeof o.zona === 'string' && typeof o.sku === 'string' &&
      (o.tipo === 'reservar' || o.tipo === 'liberar' || (o.tipo === 'confirmar' && inteiro(o.contado) && inteiro(o.reposto) && inteiro(o.base)));
    return ok ? (v as unknown as Registro) : null;
  }
  if (!isObj(v) || !inteiro(v.cursor) || !isObj(v.evento) || typeof v.evento.id !== 'string' || typeof v.evento.session !== 'string') return null;
  if (!lerEstado(v.estado) || !ehEstoque(v.estoque)) return null;
  const q = v.quadro;
  if (q === null) return v.evento.kind === 'revisar' ? (v as unknown as Registro) : null;
  const ponto = (p: unknown) => Array.isArray(p) && p.length === 3 && inteiro(p[0]) && Number.isFinite(p[1]) && Number.isFinite(p[2]);
  return isObj(q) && Array.isArray(q.caminho) && q.caminho.length > 0 && q.caminho.every(ponto) ? (v as unknown as Registro) : null;
}
