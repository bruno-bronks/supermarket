// Tipos e conferência das respostas de S4 (docs/twin/10-contrato-s4.md).
import type { Motivo } from '../runs/contrato';

export interface ItemFila {
  sessao: string;
  seq: number;
  cursor: number;
  motivo: Motivo;
  sku: string;
  zona: string;
  camera: string | null;
  balanca: string | null;
  confianca: number | null;
  saldo: number;
  no_carrinho: number;
  conferida: boolean;
  aberta_em: string;
}
interface Leitura {
  cursor: number;
  situacao: 'aberta' | 'encerrada';
  lida_em: string;
}
export interface Fila extends Leitura {
  pendencias: ItemFila[];
}
export interface ZonaPrateleira {
  zona: string;
  sku: string | null;
  saldo: number | null;
  minimo: number | null;
  contagem: 'confirmada' | 'incerta' | null;
  repostos: number | null;
  ajustes: number | null;
  sugerida: boolean;
  tarefa: { id: string; reservada_em: string } | null;
  ultima_contagem: { contado: number; reposto: number; diferenca: number; em: string } | null;
}
export interface Prateleiras extends Leitura {
  zonas: ZonaPrateleira[];
}
export interface Taxa {
  numerador: number;
  denominador: number;
  valor: number | null;
}
export interface Mapa {
  celula_m: number;
  colunas: number;
  linhas: number;
  unidade: string;
  fonte: string;
  maximo: number;
  celulas: [coluna: number, linha: number, pessoaSegundos: number][];
}
export interface Analise {
  origem: Leitura & {
    run_id: string;
    id: string;
    loja: string;
    modo: string;
    semente: number;
    parametros: Record<string, unknown>;
    pausa: string;
    periodo: { de_ms: number; ate_ms: number | null };
    zona: string | null;
    visitas_abertas: number;
    visitas_encerradas: number;
    duracao_ms: number;
  };
  avisos: string[];
  fila: { abertas: number; por_motivo: Record<Motivo, number>; mais_antiga_em: string | null };
  funil: { sku: string; retiradas: number; devolucoes: number; conversao: Taxa; desistencia: Taxa; fracao_devolvida: Taxa }[];
  sugestoes: { sku: string; amostra: number; acao: string }[];
  divergencia: { total: Taxa; por_motivo: Record<Motivo, number> };
  disponibilidade: { sku: string; zona: string; ruptura_ms: number; abaixo_minimo_ms: number; incerta_ms: number; observado_ms: number }[];
  reposicao: { sku: string; tarefas: number; repostos: number; diferenca: number }[];
  permanencia: { zona: string; visitas: number; pessoa_segundos: number; media_s: number | null }[];
  mapa: Mapa;
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const inteiro = (v: unknown) => Number.isInteger(v) && (v as number) >= 0;
const numero = (v: unknown) => typeof v === 'number' && Number.isFinite(v);
const texto = (v: unknown) => typeof v === 'string';
const lista = (v: unknown, f: (x: Obj) => boolean) => Array.isArray(v) && v.every((x) => isObj(x) && f(x));
const ehLeitura = (v: Obj) => inteiro(v.cursor) && texto(v.lida_em) && (v.situacao === 'aberta' || v.situacao === 'encerrada');
const ehTaxa = (v: unknown) => isObj(v) && inteiro(v.numerador) && inteiro(v.denominador) && (v.denominador === 0 ? v.valor === null : numero(v.valor));

export const lerFila = (v: unknown): Fila | null =>
  isObj(v) && ehLeitura(v) &&
  lista(v.pendencias, (p) => texto(p.sessao) && inteiro(p.seq) && inteiro(p.cursor) && texto(p.motivo) && texto(p.sku) && texto(p.zona) &&
    inteiro(p.saldo) && inteiro(p.no_carrinho) && typeof p.conferida === 'boolean' && texto(p.aberta_em))
    ? (v as unknown as Fila)
    : null;

export const lerPrateleiras = (v: unknown): Prateleiras | null =>
  isObj(v) && ehLeitura(v) &&
  lista(v.zonas, (z) => texto(z.zona) && typeof z.sugerida === 'boolean' && (z.tarefa === null || isObj(z.tarefa)) &&
    (z.sku === null ? z.saldo === null : inteiro(z.saldo) && inteiro(z.minimo)))
    ? (v as unknown as Prateleiras)
    : null;

export const lerAnalise = (v: unknown): Analise | null =>
  isObj(v) && isObj(v.origem) && ehLeitura(v.origem) && isObj(v.origem.periodo) && isObj(v.origem.parametros) &&
  Array.isArray(v.avisos) && isObj(v.fila) && inteiro(v.fila.abertas) && isObj(v.fila.por_motivo) &&
  lista(v.funil, (f) => texto(f.sku) && inteiro(f.retiradas) && inteiro(f.devolucoes) && ehTaxa(f.conversao) && ehTaxa(f.desistencia) && ehTaxa(f.fracao_devolvida)) &&
  Array.isArray(v.sugestoes) && isObj(v.divergencia) && ehTaxa(v.divergencia.total) && isObj(v.divergencia.por_motivo) &&
  lista(v.disponibilidade, (d) => inteiro(d.ruptura_ms) && inteiro(d.abaixo_minimo_ms) && inteiro(d.incerta_ms) && inteiro(d.observado_ms)) &&
  lista(v.reposicao, (r) => inteiro(r.tarefas) && inteiro(r.repostos) && Number.isInteger(r.diferenca)) &&
  lista(v.permanencia, (p) => texto(p.zona) && inteiro(p.visitas) && numero(p.pessoa_segundos)) &&
  isObj(v.mapa) && numero(v.mapa.maximo) && numero(v.mapa.celula_m) && inteiro(v.mapa.colunas) && inteiro(v.mapa.linhas) &&
  Array.isArray(v.mapa.celulas) && v.mapa.celulas.every((c) => Array.isArray(c) && c.length === 3 && c.every(numero))
    ? (v as unknown as Analise)
    : null;

// Assistente (S6, docs/twin/12-contrato-s6.md)
const SITUACOES = ['respondida', 'sem_amostra', 'desconhecida', 'recusada', 'esclarecer', 'interrompida'] as const;
export type SituacaoResposta = (typeof SITUACOES)[number];
export interface Valor {
  nome: string;
  valor: number | string | null;
  sku?: string;
  zona?: string;
  unidade?: string;
  numerador?: number;
  denominador?: number;
}
export interface LeituraAssistente {
  ferramenta: string;
  argumentos: Record<string, unknown>;
  run_id: string;
  cursor: number;
  lida_em: string;
  regra: string;
  valores: Valor[];
}
export interface Resposta {
  situacao: SituacaoResposta;
  classe: string | null;
  texto: string;
  leituras: LeituraAssistente[];
  avisos: string[];
  custo: { leituras: number; duracao_ms: number; tokens: number; gasto_centavos: number };
}

export const lerResposta = (v: unknown): Resposta | null =>
  isObj(v) && SITUACOES.some((s) => s === v.situacao) && texto(v.texto) && Array.isArray(v.avisos) && v.avisos.every(texto) &&
  isObj(v.custo) && inteiro(v.custo.leituras) && inteiro(v.custo.duracao_ms) && inteiro(v.custo.gasto_centavos) &&
  lista(v.leituras, (l) => texto(l.ferramenta) && texto(l.run_id) && inteiro(l.cursor) && texto(l.lida_em) && texto(l.regra) &&
    lista(l.valores, (x) => texto(x.nome) && (x.valor === null || typeof x.valor === 'number' || texto(x.valor))))
    ? (v as unknown as Resposta)
    : null;
