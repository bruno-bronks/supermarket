// Acompanha uma execução: snapshot, stream com retomada e decisão do revisor.
// Nunca calcula carrinho nem estoque; cada registro já traz o estado confirmado pela API.
import { ApiError, type RetailApi } from '../../services/retailApi';
import { lerRegistro, lerSnapshot, type Motivo, type Registro, type RegistroVisita, type Snapshot } from './contrato';
import type { Justificativa } from './Decisao';
import { ultimosPorVisita } from './linhaDoTempo';
import { criarLeitorSse } from './sse';

export type Conexao = 'conectando' | 'ao_vivo' | 'reconectando' | 'encerrada' | 'erro';
export type Decisao = 'pegar' | 'devolver' | 'ignorar';
export interface Pendencia {
  sessao: string;
  seq: number;
  sku: string;
  camera: string | null;
  balanca: string | null;
  confianca: number | null;
  motivo: Motivo;
  saldo: number;
  noCarrinho: number;
  /** A prateleira foi contada depois desta leitura. */
  conferida: boolean;
}
export interface Acompanhamento {
  runId: string;
  conexao: Conexao;
  cabecalho: Snapshot | null;
  registros: readonly Registro[];
  /** A mais antiga em aberto. Com pausa por visita pode haver outras. */
  pendencia: Pendencia | null;
  pendentes: number;
  /** Comando de revisão em andamento ou sem retorno. */
  revisao: 'livre' | 'enviando' | 'sem_retorno';
  /** Ao fim: o que foi montado pelo stream é igual ao snapshot? */
  conferido: boolean | null;
  mensagem: string;
}

const PRAZO_SEM_DADOS_MS = 45000; // três intervalos de atividade da API
const ESPERAS_MS = [1000, 2000, 5000];
const MAX_LACUNAS = 3;

/** Comparação por conteúdo, sem depender da ordem das chaves. */
function canonico(v: unknown): string {
  return JSON.stringify(v, (_k, x: unknown) =>
    typeof x === 'object' && x !== null && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => (a < b ? -1 : 1))) : x,
  );
}

function pendenciaDe(r: RegistroVisita | undefined, registros: readonly Registro[]): Pendencia | null {
  const p = r?.estado.pending;
  if (!r || !p) return null;
  const texto = (v: unknown) => (typeof v === 'string' ? v : null);
  const sku = String(p.sku);
  return {
    sessao: r.evento.session,
    seq: r.estado.seq,
    sku,
    camera: texto(p.camera),
    balanca: texto(p.balanca),
    confianca: typeof p.confianca === 'number' ? p.confianca : null,
    motivo: p.motivo as Motivo,
    saldo: registros[registros.length - 1].estoque[sku]?.saldo ?? 0,
    noCarrinho: r.estado.cart[sku] ?? 0,
    conferida: registros.some((x) => x.operacao?.tipo === 'confirmar' && x.operacao.sku === sku && x.operacao.base! >= r.cursor),
  };
}

export class ControleAcompanhamento {
  private atual: Acompanhamento;
  private readonly ouvintes = new Set<() => void>();
  private readonly fim = new AbortController();
  private corpoRevisao: string | null = null;

  constructor(
    private readonly api: RetailApi,
    readonly runId: string,
    private readonly esperar: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms)),
  ) {
    this.atual = {
      runId, conexao: 'conectando', cabecalho: null, registros: [], pendencia: null, pendentes: 0, revisao: 'livre', conferido: null, mensagem: 'Conectando…',
    };
  }

  assinar = (f: () => void) => {
    this.ouvintes.add(f);
    return () => void this.ouvintes.delete(f);
  };
  ler = () => this.atual;
  parar() {
    this.fim.abort();
  }

  private mudar(p: Partial<Acompanhamento>) {
    if (this.fim.signal.aborted) return;
    this.atual = { ...this.atual, ...p };
    this.ouvintes.forEach((f) => f());
  }
  private get rota() {
    return `/v1/runs/${encodeURIComponent(this.runId)}`;
  }

  private async snapshot(): Promise<Snapshot> {
    const s = lerSnapshot(await this.api.pedirJson(this.rota, 'revisor'));
    if (!s) throw new ApiError('resposta', 200, 'Snapshot fora do contrato');
    return s;
  }

  /** Mantém a conexão até o fim, um erro definitivo ou parar(). */
  async acompanhar(): Promise<void> {
    let falhas = 0;
    let lacunas = 0;
    while (!this.fim.signal.aborted) {
      const antes = this.atual.registros.length;
      try {
        if (!this.atual.cabecalho) this.mudar({ cabecalho: await this.snapshot() });
        const r = await this.lerStream();
        if (r === 'fim') return await this.conferir();
        if (this.atual.registros.length > antes) falhas = lacunas = 0;
        if (r === 'lacuna') {
          if (++lacunas > MAX_LACUNAS) throw new ApiError('resposta', null, 'O stream continua pulando registros');
          // Ressincroniza: lê o snapshot e retoma do último cursor aplicado.
          this.mudar({ cabecalho: await this.snapshot(), conexao: 'reconectando', mensagem: 'Lacuna no stream. Retomando do último registro.' });
          continue;
        }
      } catch (e) {
        if (this.fim.signal.aborted) return;
        if (this.atual.registros.length > antes) falhas = 0;
        if (e instanceof ApiError && e.tipo !== 'transitoria') {
          const texto = e.tipo === 'acesso' ? 'Execução inexistente ou de outra loja' : e.detalhe;
          return this.mudar({ conexao: 'erro', mensagem: `${texto}${e.status ? ` (HTTP ${e.status})` : ''}.` });
        }
      }
      this.mudar({ conexao: 'reconectando', mensagem: 'Sem conexão com a API. A tela mostra o último registro recebido.' });
      await this.esperar(ESPERAS_MS[Math.min(falhas++, ESPERAS_MS.length - 1)]);
    }
  }

  private async lerStream(): Promise<'fim' | 'lacuna' | 'queda'> {
    const conexao = new AbortController();
    const abortar = () => conexao.abort();
    this.fim.signal.addEventListener('abort', abortar);
    let timer = setTimeout(abortar, PRAZO_SEM_DADOS_MS);
    try {
      const corpo = await this.api.abrirStream(`${this.rota}/stream`, 'revisor', this.atual.registros.length, conexao.signal);
      this.mudar({ conexao: 'ao_vivo', mensagem: this.mensagemAoVivo() });
      const leitor = corpo.getReader();
      const separar = criarLeitorSse();
      for (;;) {
        const { done, value } = await leitor.read();
        if (done) return 'queda';
        clearTimeout(timer);
        timer = setTimeout(abortar, PRAZO_SEM_DADOS_MS);
        const novos: Registro[] = [];
        let resultado: 'fim' | 'lacuna' | null = null;
        for (const m of separar(value)) {
          if (m.event === 'fim') {
            resultado = 'fim';
            break;
          }
          if (m.event !== 'registro') continue;
          const r = lerRegistro(JSON.parse(m.data));
          if (!r) throw new ApiError('resposta', 200, 'Registro fora do contrato');
          const ultimo = this.atual.registros.length + novos.length;
          if (r.cursor <= ultimo) continue; // duplicata
          if (r.cursor !== ultimo + 1) {
            resultado = 'lacuna';
            break;
          }
          novos.push(r);
        }
        if (novos.length) this.aplicar(novos);
        if (resultado) return resultado;
      }
    } finally {
      clearTimeout(timer);
      this.fim.signal.removeEventListener('abort', abortar);
      conexao.abort();
    }
  }

  private mensagemAoVivo(p: Pendencia | null = this.atual.pendencia) {
    if (!p) return 'Acompanhando ao vivo.';
    return this.atual.cabecalho?.pausa === 'visita'
      ? `${p.sessao} aguarda decisão. Os outros clientes continuam.`
      : `${p.sessao} aguarda decisão. A simulação está pausada.`;
  }

  private aplicar(novos: Registro[]) {
    const registros = [...this.atual.registros, ...novos];
    const abertas = [...ultimosPorVisita(registros, registros.length).values()].filter((r) => r.estado.pending).sort((a, b) => a.cursor - b.cursor);
    const pendencia = pendenciaDe(abertas[0], registros);
    const mudou = pendencia?.sessao !== this.atual.pendencia?.sessao || pendencia?.seq !== this.atual.pendencia?.seq;
    if (mudou) this.corpoRevisao = null;
    this.mudar({ registros, pendencia, pendentes: abertas.length, ...(mudou && { revisao: 'livre', mensagem: this.mensagemAoVivo(pendencia) }) });
  }

  private async conferir() {
    const s = await this.snapshot();
    const sessoes = Object.fromEntries([...ultimosPorVisita(this.atual.registros, this.atual.registros.length)].map(([id, r]) => [id, r.estado]));
    const estoque = this.atual.registros.at(-1)?.estoque ?? s.estoque;
    const conferido = s.cursor === this.atual.registros.length && canonico([sessoes, estoque]) === canonico([s.sessoes, s.estoque]);
    this.mudar({
      conexao: 'encerrada',
      cabecalho: s,
      conferido,
      mensagem: conferido ? 'Execução encerrada. A tela confere com o estado final da API.' : 'Execução encerrada, mas a tela difere do estado final da API.',
    });
  }

  /** Só por ação de uma pessoa. Sem retorno, apenas a mesma decisão pode ser reenviada. */
  async decidir(decisao: Decisao, justificativa: Justificativa): Promise<void> {
    const p = this.atual.pendencia;
    if (!p || this.atual.revisao !== 'livre') return;
    const seq = p.seq + 1;
    this.corpoRevisao = JSON.stringify({ evento: { id: `${p.sessao}-${seq}`, session: p.sessao, seq, kind: 'revisar', decisao }, justificativa });
    await this.enviarRevisao();
  }

  async reenviarDecisao(): Promise<void> {
    if (this.atual.revisao === 'sem_retorno') await this.enviarRevisao();
  }

  private async enviarRevisao() {
    const corpo = this.corpoRevisao;
    if (!corpo) return;
    this.mudar({ revisao: 'enviando', mensagem: 'Enviando a decisão…' });
    try {
      await this.api.pedirJson(`${this.rota}/events`, 'revisor', corpo);
      // A pendência some quando o registro chega pelo stream, nunca por suposição da tela.
      if (this.corpoRevisao === corpo) this.mudar({ mensagem: 'Decisão gravada. Aguardando o registro no stream.' });
    } catch (e) {
      if (this.corpoRevisao !== corpo) return; // o stream já mostrou que a pendência foi resolvida
      const erro = e instanceof ApiError ? e : new ApiError('resposta', null, String(e));
      if (erro.tipo === 'transitoria' || erro.tipo === 'resposta')
        this.mudar({ revisao: 'sem_retorno', mensagem: 'Sem retorno da API. A decisão pode ou não ter sido gravada.' });
      else this.mudar({ revisao: 'livre', mensagem: `Decisão recusada (HTTP ${erro.status}): ${erro.detalhe}.` });
    }
  }
}
