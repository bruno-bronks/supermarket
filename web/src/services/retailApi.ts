// Cliente REST da API v0.2 (S2). Só o modo conectado importa este módulo.
// O corpo de um comando é serializado uma única vez: toda nova tentativa reenvia
// exatamente os mesmos bytes, com o mesmo ID, e a API responde duplicado=true.
import type { FunnelRow, ReplayEvent, VisitState } from '../replay/types';
import { emPiloto, SESSAO_MUDOU, usoRecente } from './sessao';

/** Chaves públicas do laboratório (docs/api.md). Nunca colocar credencial real aqui. */
export const PERFIS = { edge: 'rio-edge', revisor: 'rio-revisor', gestor: 'rio-gestor', repositor: 'rio-repositor' } as const;
export type Perfil = keyof typeof PERFIS;

/** No piloto, a identidade vem do cookie da sessão e a chave pública nunca é enviada. */
const identificacao = (perfil: Perfil): Record<string, string> =>
  !emPiloto() ? { 'X-Demo-Key': PERFIS[perfil] } : usoRecente() ? { 'X-Atividade': '1' } : {};

/**
 * acesso: 401/403/404 • conflito: 409 • invalido: 422 e demais 4xx
 * transitoria: rede, prazo, 408, 429 e 5xx • resposta: 2xx fora do contrato
 */
export type TipoFalha = 'acesso' | 'conflito' | 'invalido' | 'transitoria' | 'resposta';

export class ApiError extends Error {
  constructor(
    public readonly tipo: TipoFalha,
    public readonly status: number | null,
    public readonly detalhe: string,
    public tentativas = 1,
  ) {
    super(detalhe);
    this.name = 'ApiError';
  }
}

export interface RetornoEvento {
  duplicado: boolean;
  estado: VisitState;
  tentativas: number;
}
export interface Indicadores {
  funil: FunnelRow[];
  sugestoes: { sku: string; amostra: number; acao: string }[];
}

export const MAX_TENTATIVAS = 3;
export const ESPERAS_MS = [500, 1500] as const;
export const PRAZO_MS = 5000;

interface Opcoes {
  base?: string;
  fetch?: typeof fetch;
  esperar?: (ms: number) => Promise<void>;
  prazoMs?: number;
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const inteiro = (v: unknown): v is number => Number.isInteger(v) && (v as number) >= 0;

/** Confere o estado devolvido. Retorna null se não seguir o formato da API. */
export function lerEstado(v: unknown): VisitState | null {
  if (!isObj(v) || !inteiro(v.seq) || v.seq < 1 || !inteiro(v.total_centavos) || typeof v.closed !== 'boolean') return null;
  if (!isObj(v.cart) || !Object.values(v.cart).every(inteiro)) return null;
  if (v.pending !== null && !isObj(v.pending)) return null;
  return v as unknown as VisitState;
}

function lerIndicadores(v: unknown): Indicadores | null {
  if (!isObj(v) || !Array.isArray(v.funil) || !Array.isArray(v.sugestoes)) return null;
  const ok = v.funil.every(
    (r) =>
      isObj(r) && typeof r.sku === 'string' && inteiro(r.sessoes_com_retirada) && inteiro(r.retiradas) &&
      inteiro(r.devolucoes) && inteiro(r.sessoes_com_compra_simulada) &&
      (r.conversao === null || typeof r.conversao === 'number'),
  );
  return ok ? (v as unknown as Indicadores) : null;
}

/** FastAPI: detail é texto nos erros de domínio e lista com loc/msg no 422. */
// O código HTTP é acrescentado por quem mostra a mensagem.
function lerDetalhe(corpo: unknown, status: number): string {
  const d = isObj(corpo) ? corpo.detail : undefined;
  if (typeof d === 'string') return d;
  if (Array.isArray(d))
    return d
      .filter(isObj)
      .map((e) => `${Array.isArray(e.loc) ? e.loc.filter((p) => p !== 'body').join('.') : '?'}: ${String(e.msg ?? 'inválido')}`)
      .join('; ');
  return status >= 500 ? 'API fora do ar ou com falha' : 'sem detalhe';
}

function tipoDoStatus(s: number): TipoFalha {
  // Sessão encerrada ou vínculo retirado: quem mostra a tela relê o acesso.
  if (emPiloto() && (s === 401 || s === 403)) dispatchEvent(new Event(SESSAO_MUDOU));
  if (s === 401 || s === 403 || s === 404) return 'acesso';
  if (s === 409) return 'conflito';
  if (s === 408 || s === 429 || s >= 500) return 'transitoria';
  return 'invalido';
}

export class RetailApi {
  private readonly base: string;
  private readonly buscar: typeof fetch;
  private readonly esperar: (ms: number) => Promise<void>;
  private readonly prazoMs: number;
  /**
   * Falha de laboratório: a API recebe e grava, mas o retorno é descartado aqui.
   * Cada unidade descarta o retorno de uma tentativa de POST.
   */
  perdasDeRetorno = 0;

  constructor(o: Opcoes = {}) {
    this.base = o.base ?? '';
    this.buscar = o.fetch ?? ((...a) => fetch(...a));
    this.esperar = o.esperar ?? ((ms) => new Promise((r) => setTimeout(r, ms)));
    this.prazoMs = o.prazoMs ?? PRAZO_MS;
  }

  async enviarEvento(corpo: string, perfil: Perfil, aoTentar?: (n: number) => void): Promise<RetornoEvento> {
    const { json, tentativas } = await this.pedir('/v1/events', perfil, corpo, aoTentar);
    const estado = isObj(json) ? lerEstado(json.estado) : null;
    const duplicado = isObj(json) ? json.duplicado : undefined;
    const seq = (JSON.parse(corpo) as ReplayEvent).seq;
    if (!estado || typeof duplicado !== 'boolean' || estado.seq < seq)
      throw new ApiError('resposta', 200, 'Retorno fora do contrato da API', tentativas);
    return { duplicado, estado, tentativas };
  }

  async consultarSessao(sessao: string): Promise<VisitState> {
    const { json, tentativas } = await this.pedir(`/v1/sessions/${encodeURIComponent(sessao)}`, 'revisor');
    const estado = lerEstado(json);
    if (!estado) throw new ApiError('resposta', 200, 'Estado fora do contrato da API', tentativas);
    return estado;
  }

  async indicadores(): Promise<Indicadores> {
    const { json, tentativas } = await this.pedir('/v1/insights', 'gestor');
    const r = lerIndicadores(json);
    if (!r) throw new ApiError('resposta', 200, 'Indicadores fora do contrato da API', tentativas);
    return r;
  }

  /** Pedido com as mesmas regras de repetição; quem chama valida o conteúdo. */
  async pedirJson(rota: string, perfil: Perfil, corpo?: string): Promise<unknown> {
    return (await this.pedir(rota, perfil, corpo)).json;
  }

  /** SSE por fetch: EventSource não envia X-Demo-Key. Uma tentativa só; quem chama reconecta. */
  async abrirStream(rota: string, perfil: Perfil, cursor: number, sinal: AbortSignal): Promise<ReadableStream<Uint8Array>> {
    const res = await this.buscar(this.base + rota, {
      headers: { ...identificacao(perfil), 'Last-Event-ID': String(cursor), Accept: 'text/event-stream' },
      cache: 'no-store',
      signal: sinal,
    });
    if (!res.ok) {
      const json: unknown = await res.json().catch(() => undefined);
      throw new ApiError(tipoDoStatus(res.status), res.status, lerDetalhe(json, res.status));
    }
    if (!res.body || !res.headers.get('content-type')?.includes('text/event-stream'))
      throw new ApiError('resposta', res.status, 'A API não respondeu com um stream');
    return res.body;
  }

  private async pedir(rota: string, perfil: Perfil, corpo?: string, aoTentar?: (n: number) => void) {
    for (let n = 1; ; n++) {
      aoTentar?.(n);
      try {
        return { json: await this.umaTentativa(rota, perfil, corpo), tentativas: n };
      } catch (e) {
        const erro = e instanceof ApiError ? e : new ApiError('transitoria', null, 'Sem resposta da API');
        erro.tentativas = n;
        if (erro.tipo !== 'transitoria' || n >= MAX_TENTATIVAS) throw erro;
        await this.esperar(ESPERAS_MS[n - 1]);
      }
    }
  }

  private async umaTentativa(rota: string, perfil: Perfil, corpo?: string): Promise<unknown> {
    const prazo = new AbortController();
    const timer = setTimeout(() => prazo.abort(), this.prazoMs);
    try {
      const res = await this.buscar(this.base + rota, {
        method: corpo === undefined ? 'GET' : 'POST',
        headers: {
          ...identificacao(perfil),
          ...(corpo === undefined ? {} : { 'Content-Type': 'application/json' }),
        },
        body: corpo,
        cache: 'no-store',
        signal: prazo.signal,
      });
      const texto = await res.text();
      if (corpo !== undefined && this.perdasDeRetorno > 0) {
        this.perdasDeRetorno--;
        throw new ApiError('transitoria', null, 'Retorno perdido (falha simulada)');
      }
      let json: unknown;
      try {
        json = JSON.parse(texto);
      } catch {
        json = undefined;
      }
      if (!res.ok) throw new ApiError(tipoDoStatus(res.status), res.status, lerDetalhe(json, res.status));
      return json;
    } finally {
      clearTimeout(timer);
    }
  }
}
