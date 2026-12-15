// Leitor do replay S1. Valida, nunca recalcula: estado, estoque e centavos
// vêm do arquivo exatamente como foram gravados por replay_twin.py.
import Ajv2020, { type ErrorObject } from 'ajv/dist/2020';
import frameSchema from '../../../contracts/twin/frame.schema.json';
import eventSchema from '../../../contracts/event.json';
import { ReplayError, type Frame, type Replay, type Store } from './types';

const ajv = new Ajv2020({ allErrors: false, strict: false });
const validateFrame = ajv.compile<Frame>(frameSchema);
const validateEvent = ajv.compile(eventSchema);

const isObj = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

function describeAjv(errors: ErrorObject[] | null | undefined): string {
  const e = errors?.[0];
  if (!e) return 'formato inválido';
  const params = e.params as Record<string, unknown>;
  const campo =
    e.keyword === 'required'
      ? `${e.instancePath || ''}/${String(params.missingProperty)}`
      : e.keyword === 'additionalProperties'
        ? `${e.instancePath || ''}/${String(params.additionalProperty)}`
        : e.instancePath || '(raiz)';
  const regra =
    e.keyword === 'required'
      ? 'campo obrigatório ausente'
      : e.keyword === 'additionalProperties'
        ? 'campo não previsto no contrato'
        : e.keyword === 'enum'
          ? `valor fora da lista ${JSON.stringify(params.allowedValues)}`
          : (e.message ?? e.keyword);
  return `${campo}: ${regra}`;
}

function deepEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b))
    return a.length === b.length && a.every((v, i) => deepEqual(v, b[i]));
  if (isObj(a) && isObj(b)) {
    const ka = Object.keys(a);
    return ka.length === Object.keys(b).length && ka.every((k) => k in b && deepEqual(a[k], b[k]));
  }
  return false;
}

function deepFreeze<T>(v: T): T {
  if (typeof v === 'object' && v !== null) {
    Object.values(v as object).forEach(deepFreeze);
    Object.freeze(v);
  }
  return v;
}

export function parseStore(raw: unknown, arquivo: string): Store {
  if (!isObj(raw)) throw new ReplayError(arquivo, null, 'arquivo vazio ou não é um objeto JSON');
  const s = raw as unknown as Store;
  const num = (v: unknown) => typeof v === 'number' && Number.isFinite(v) && v > 0;
  if (typeof s.id !== 'string' || !num(s.largura) || !num(s.profundidade))
    throw new ReplayError(arquivo, null, 'loja sem id ou dimensões positivas');
  if (!Array.isArray(s.gondolas) || s.gondolas.length === 0)
    throw new ReplayError(arquivo, null, 'loja sem gôndolas');
  const ids = new Set<string>();
  s.gondolas.forEach((g, i) => {
    if (ids.has(g.id)) throw new ReplayError(arquivo, i, `gôndola ${g.id} repetida`);
    ids.add(g.id);
    const [x, z] = g.centro;
    if (x - g.largura / 2 < 0 || x + g.largura / 2 > s.largura || z - g.profundidade / 2 < 0 || z + g.profundidade / 2 > s.profundidade)
      throw new ReplayError(arquivo, i, `gôndola ${g.id} fora da planta`);
  });
  return deepFreeze(structuredClone(s));
}

/**
 * Valida o replay contra os contratos e a planta. Em erro lança ReplayError
 * com arquivo, índice e motivo; a reprodução não deve começar.
 */
export function parseReplay(raw: unknown, store: Store, arquivo: string): Replay {
  if (!isObj(raw)) throw new ReplayError(arquivo, null, 'arquivo vazio ou não é um objeto JSON');
  const frames = raw.frames;
  if (!Array.isArray(frames) || frames.length === 0)
    throw new ReplayError(arquivo, null, 'nenhum quadro para reproduzir');
  if (raw.loja !== undefined && !deepEqual(raw.loja, store))
    throw new ReplayError(arquivo, null, `loja do replay difere de loja.json (${store.id})`);

  const skus = new Set(store.gondolas.map((g) => g.sku).filter((s): s is string => !!s));
  const ids = new Set<string>();
  const seqBySession = new Map<string, number>();
  let lastSeq = 0;
  let prevT = -1;

  frames.forEach((f: unknown, i: number) => {
    if (!validateFrame(f)) throw new ReplayError(arquivo, i, `quadro inválido • ${describeAjv(validateFrame.errors)}`);
    if (f.t_ms <= prevT)
      throw new ReplayError(arquivo, i, `tempo ${f.t_ms} ms não é posterior ao quadro anterior (${prevT} ms)`);
    prevT = f.t_ms;

    const [x, z] = f.xz;
    if (!(x >= 0 && x <= store.largura && z >= 0 && z <= store.profundidade))
      throw new ReplayError(arquivo, i, `posição [${x}, ${z}] fora da planta ${store.largura} × ${store.profundidade} m`);
    if (f.zona && !store.gondolas.some((g) => g.id === f.zona))
      throw new ReplayError(arquivo, i, `zona ${f.zona} inexistente na loja`);

    for (const [nome, inv] of [['estoque', f.estoque], ['carrinho', f.estado.cart]] as const)
      for (const sku of Object.keys(inv))
        if (!skus.has(sku)) throw new ReplayError(arquivo, i, `${nome} com SKU ${sku} sem gôndola na loja`);

    if (f.evento) {
      if (!validateEvent(f.evento)) throw new ReplayError(arquivo, i, `evento fora de event.json • ${describeAjv(validateEvent.errors)}`);
      const ev = f.evento;
      if (ids.has(ev.id)) throw new ReplayError(arquivo, i, `ID de evento ${ev.id} repetido`);
      ids.add(ev.id);
      const esperado = (seqBySession.get(ev.session) ?? 0) + 1;
      if (ev.seq !== esperado)
        throw new ReplayError(arquivo, i, `sequência ${ev.seq} na sessão ${ev.session}; esperado ${esperado}`);
      seqBySession.set(ev.session, ev.seq);
      lastSeq = ev.seq;
    } else if (i === 0) {
      throw new ReplayError(arquivo, i, 'primeiro quadro precisa abrir a sessão com um evento');
    }
    if (f.estado.seq !== lastSeq)
      throw new ReplayError(arquivo, i, `estado na sequência ${f.estado.seq}; último evento tem sequência ${lastSeq}`);
  });

  if (seqBySession.size !== 1)
    throw new ReplayError(arquivo, null, `S1 reproduz uma visita; encontradas ${seqBySession.size} sessões`);

  return deepFreeze(structuredClone({ loja: store, frames, indicadores: raw.indicadores } as Replay));
}
