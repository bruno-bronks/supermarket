// Funções puras: do histórico de registros ao que se vê no instante t.
import type { Frame } from '../../replay/types';
import type { VisitanteCena } from '../../scene/engine';
import type { Registro, RegistroVisita } from './contrato';

const PERMANENCIA_SAIDA_MS = 600;

export interface Trajeto {
  frames: Frame[];
  entrou: number;
  /** Instante da saída, ou null se a visita está aberta. */
  saiu: number | null;
}
export interface LinhaDoTempo {
  /** Instante de cada registro. Revisão e prateleira não têm instante próprio: vale o maior já gravado. */
  instantes: number[];
  trajetos: Map<string, Trajeto>;
  /** Até onde todas as posições são conhecidas. */
  limite: number;
}

export function montarLinha(registros: readonly Registro[], encerrada: boolean): LinhaDoTempo {
  const instantes: number[] = [];
  const trajetos = new Map<string, Trajeto>();
  const emRevisao = new Set<string>();
  let t = 0;
  for (const r of registros) {
    if (r.operacao) {
      instantes.push(t);
      continue;
    }
    const { session, kind } = r.evento;
    let v = trajetos.get(session);
    if (r.quadro) {
      const { caminho, zona } = r.quadro;
      t = Math.max(t, caminho[caminho.length - 1][0]);
      if (!v) trajetos.set(session, (v = { frames: [], entrou: caminho[0][0], saiu: null }));
      const estoque = {}; // a cena lê o estoque à parte; aqui só importa o trajeto
      for (const [t_ms, x, z] of caminho) {
        // O trecho começa onde o anterior terminou.
        if (v.frames.length && t_ms <= v.frames[v.frames.length - 1].t_ms) continue;
        v.frames.push({ t_ms, xz: [x, z], estado: r.estado, estoque });
      }
      const i = v.frames.length - 1;
      v.frames[i] = { ...v.frames[i], evento: r.evento, ...(zona && { zona }) };
      if (kind === 'sair') v.saiu = t;
    } else if (v) {
      // Com pausa por visita, os outros seguiram durante a revisão; este cliente ficou parado até aqui.
      const u = v.frames[v.frames.length - 1];
      if (u.t_ms < t) v.frames.push({ t_ms: t, xz: u.xz, estado: r.estado, estoque: {} });
    }
    if (r.estado.pending) emRevisao.add(session);
    else emRevisao.delete(session);
    instantes.push(t);
  }
  // Quem caminha só revela o trajeto no próximo evento. A cena espera pelo mais atrasado.
  // Quem aguarda revisão está parado, portanto não segura a cena.
  const abertos = [...trajetos].filter(([id, v]) => v.saiu === null && !emRevisao.has(id)).map(([, v]) => v.frames[v.frames.length - 1].t_ms);
  return { instantes, trajetos, limite: encerrada ? t : Math.min(t, ...abertos) };
}

/** Quantos registros já ocorreram em t. */
export function ocorridos(instantes: readonly number[], t: number): number {
  let lo = 0;
  let hi = instantes.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (instantes[m] <= t) lo = m + 1;
    else hi = m;
  }
  return lo;
}

/** Último registro de cada visita entre os n primeiros. */
export function ultimosPorVisita(registros: readonly Registro[], n: number): Map<string, RegistroVisita> {
  const m = new Map<string, RegistroVisita>();
  for (const r of registros.slice(0, n)) if (r.evento) m.set(r.evento.session, r);
  return m;
}

export function visitantesEm(linha: LinhaDoTempo, ultimos: ReadonlyMap<string, RegistroVisita>, t: number): VisitanteCena[] {
  const r: VisitanteCena[] = [];
  for (const [id, v] of linha.trajetos) {
    const u = ultimos.get(id);
    if (u && t >= v.entrou && (v.saiu === null || t <= v.saiu + PERMANENCIA_SAIDA_MS)) r.push({ id, frames: v.frames, cart: u.estado.cart });
  }
  return r;
}
