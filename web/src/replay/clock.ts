// Funções puras de busca por tempo (DT02). Sem rede, sem efeitos colaterais.
import type { Frame, ReplayEvent } from './types';

/** Maior índice i com frames[i].t_ms ≤ t (limitado a 0). */
export function frameIndexAt(frames: readonly Frame[], t: number): number {
  let lo = 0;
  let hi = frames.length - 1;
  if (t >= frames[hi].t_ms) return hi;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (frames[mid].t_ms <= t) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/** Interpola apenas a posição entre i e i+1; no último quadro mantém a posição. */
export function positionAt(frames: readonly Frame[], t: number): [number, number] {
  const i = frameIndexAt(frames, t);
  const a = frames[i];
  const b = frames[i + 1];
  if (!b || t <= a.t_ms) return [a.xz[0], a.xz[1]];
  const k = (t - a.t_ms) / (b.t_ms - a.t_ms);
  return [a.xz[0] + (b.xz[0] - a.xz[0]) * k, a.xz[1] + (b.xz[1] - a.xz[1]) * k];
}

const cumCache = new WeakMap<readonly Frame[], number[]>();
function cumulative(frames: readonly Frame[]): number[] {
  let c = cumCache.get(frames);
  if (!c) {
    c = [0];
    for (let i = 1; i < frames.length; i++) {
      const [x0, z0] = frames[i - 1].xz;
      const [x1, z1] = frames[i].xz;
      c.push(c[i - 1] + Math.hypot(x1 - x0, z1 - z0));
    }
    cumCache.set(frames, c);
  }
  return c;
}

/** Distância percorrida até t (m). Base da passada do avatar: parado ⇒ pés parados. */
export function distanceAt(frames: readonly Frame[], t: number): number {
  const i = frameIndexAt(frames, t);
  const c = cumulative(frames);
  const [x, z] = positionAt(frames, t);
  const [xi, zi] = frames[i].xz;
  return c[i] + Math.hypot(x - xi, z - zi);
}

/** Direção do deslocamento no segmento atual, ou null se parado. */
export function headingAt(frames: readonly Frame[], t: number): [number, number] | null {
  const i = frameIndexAt(frames, t);
  const a = frames[i];
  const b = frames[i + 1];
  if (!b) return null;
  const dx = b.xz[0] - a.xz[0];
  const dz = b.xz[1] - a.xz[1];
  const len = Math.hypot(dx, dz);
  return len < 1e-9 ? null : [dx / len, dz / len];
}

export const eventIndices = (frames: readonly Frame[]): number[] =>
  frames.flatMap((f, i) => (f.evento ? [i] : []));

export function nextEventTime(frames: readonly Frame[], t: number): number | null {
  return frames.find((f) => f.evento && f.t_ms > t)?.t_ms ?? null;
}

export function prevEventTime(frames: readonly Frame[], t: number): number | null {
  let r: number | null = null;
  for (const f of frames) if (f.evento && f.t_ms < t) r = f.t_ms;
  return r;
}

export type Movimento = 'pegar' | 'devolver' | 'ignorar' | 'conflito';
export interface MovementInfo {
  t_ms: number;
  eventId: string;
  movimento: Movimento;
  saldo: number | undefined;
}

function movementOf(ev: ReplayEvent): Movimento | null {
  if (ev.kind === 'revisar') return ev.decisao ?? null;
  if (ev.kind !== 'observar') return null;
  return ev.camera && ev.camera === ev.balanca ? ev.camera : 'conflito';
}

/** Último movimento do SKU até t; null ⇒ “sem movimentação”. */
export function lastMovement(frames: readonly Frame[], t: number, sku: string): MovementInfo | null {
  let r: MovementInfo | null = null;
  for (const f of frames) {
    if (f.t_ms > t) break;
    const ev = f.evento;
    const mov = ev && ev.sku === sku ? movementOf(ev) : null;
    if (ev && mov) r = { t_ms: f.t_ms, eventId: ev.id, movimento: mov, saldo: f.estoque[sku] };
  }
  return r;
}

export interface TimelineEntry {
  id: string;
  t_ms: number;
  kind: ReplayEvent['kind'];
  sku: string | null;
  movimento: Movimento | null;
  total_centavos: number;
  frameIndex: number;
}

/** Eventos até t, recompostos do arquivo (sem estado acumulado entre chamadas). */
export function visitTimeline(frames: readonly Frame[], t: number): TimelineEntry[] {
  const out: TimelineEntry[] = [];
  frames.forEach((f, i) => {
    if (f.evento && f.t_ms <= t)
      out.push({
        id: f.evento.id,
        t_ms: f.t_ms,
        kind: f.evento.kind,
        sku: f.evento.sku ?? null,
        movimento: movementOf(f.evento),
        total_centavos: f.estado.total_centavos,
        frameIndex: i,
      });
  });
  return out;
}
