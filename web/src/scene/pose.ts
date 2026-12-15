// Pose pura do avatar (V01) a partir do replay. Sem Three.js, sem relógio, sem rede:
// o mesmo (frames, t, store) sempre devolve a mesma pose, o que permite arrastar a
// linha do tempo para qualquer lado e testar o comportamento sem WebGL.
import { distanceAt, frameIndexAt, headingAt, positionAt } from '../replay/clock';
import type { Frame, Gondola, Store } from '../replay/types';

/** Comprimento de um ciclo completo de passada (dois passos), em metros. */
export const CICLO_PASSADA_M = 1.2;
/** Janela de subida/descida do alcance em torno de um evento `observar`, em ms. */
export const JANELA_ALCANCE_MS = 500;
/** Altura (m) do ponto alvo na face da gôndola. */
export const ALTURA_ALCANCE_M = 1.1;
/** Direção inicial quando nunca houve deslocamento: de frente para o fundo da loja (-Z). */
const YAW_INICIAL = Math.PI;

export interface AvatarPose {
  x: number;
  z: number;
  /** Rotação em torno de Y: a frente do avatar aponta para (sen yaw, cos yaw) no plano XZ. */
  yaw: number;
  /** Fase da passada em [-1, 1]; constante enquanto o cliente está parado. */
  stride: number;
  /** 0 = braço relaxado, 1 = braço estendido ao produto. */
  reach: number;
  reachTarget: [number, number, number] | null;
  walking: boolean;
}

const yawDe = (dx: number, dz: number): number => Math.atan2(dx, dz);

/** Última direção de deslocamento não nula até o quadro i (inclusive), ou null. */
function ultimaDirecao(frames: readonly Frame[], i: number): number | null {
  for (let j = Math.min(i, frames.length - 2); j >= 0; j--) {
    const dx = frames[j + 1].xz[0] - frames[j].xz[0];
    const dz = frames[j + 1].xz[1] - frames[j].xz[1];
    if (Math.hypot(dx, dz) > 1e-9) return yawDe(dx, dz);
  }
  return null;
}

function gondolaDaZona(store: Store, zona: string | undefined): Gondola | undefined {
  return zona ? store.gondolas.find((g) => g.id === zona) : undefined;
}

/** Ponto na face da gôndola voltada ao cliente, na altura do alcance. */
function pontoNaFace(g: Gondola, cliente: readonly [number, number]): [number, number, number] {
  const lado = cliente[0] >= g.centro[0] ? 1 : -1;
  const meia = g.profundidade / 2;
  const z = Math.min(g.centro[1] + meia, Math.max(g.centro[1] - meia, cliente[1]));
  return [g.centro[0] + lado * (g.largura / 2), ALTURA_ALCANCE_M, z];
}

export function avatarPose(frames: readonly Frame[], t: number, store: Store): AvatarPose {
  const [x, z] = positionAt(frames, t);
  const i = frameIndexAt(frames, t);
  const rumo = headingAt(frames, t);
  const walking = rumo !== null;

  const stride = Math.sin((distanceAt(frames, t) * 2 * Math.PI) / CICLO_PASSADA_M);

  let yaw: number;
  if (rumo) {
    yaw = yawDe(rumo[0], rumo[1]);
  } else {
    const g = gondolaDaZona(store, frames[i].zona);
    if (g && Math.hypot(g.centro[0] - x, g.centro[1] - z) > 1e-6) {
      yaw = yawDe(g.centro[0] - x, g.centro[1] - z);
    } else {
      yaw = ultimaDirecao(frames, i) ?? YAW_INICIAL;
    }
  }

  // Alcance: rampa de subida antes do evento, 1 no instante, rampa de descida depois.
  let reach = 0;
  let alvoIdx = -1;
  for (let k = 0; k < frames.length; k++) {
    const f = frames[k];
    if (f.evento?.kind !== 'observar' || !f.zona) continue;
    const d = t - f.t_ms;
    if (d < -JANELA_ALCANCE_MS || d > JANELA_ALCANCE_MS) continue;
    const lin = d <= 0 ? 1 + d / JANELA_ALCANCE_MS : 1 - d / JANELA_ALCANCE_MS;
    const suave = lin * lin * (3 - 2 * lin);
    if (suave > reach) {
      reach = suave;
      alvoIdx = k;
    }
  }

  let reachTarget: [number, number, number] | null = null;
  if (alvoIdx >= 0) {
    const g = gondolaDaZona(store, frames[alvoIdx].zona);
    if (g) reachTarget = pontoNaFace(g, frames[alvoIdx].xz);
    else reach = 0;
  }

  return { x, z, yaw, stride, reach, reachTarget, walking };
}
