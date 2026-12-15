// Execução conectada: um comando por vez, estado sempre vindo da API.
// Sem React e sem relógio, para testar cada regra de docs/twin/04-integracao.md.
import type { ReplayEvent, VisitState } from '../../replay/types';
import { ApiError, type Perfil, type RetailApi } from '../../services/retailApi';
import { criarRoteiro, novoRunId, type CenarioId, type Passo } from './roteiro';

export type Situacao =
  | 'pronta' // aceita o próximo comando do roteiro
  | 'enviando'
  | 'revisao' // pendência na API, espera decisão humana
  | 'fora_sincronia' // não se sabe se a API gravou; só o mesmo comando pode ser reenviado
  | 'suspensa' // 409: reconciliar antes de seguir
  | 'interrompida' // sem continuação segura; iniciar outra execução
  | 'encerrada';

export type Decisao = 'pegar' | 'devolver' | 'ignorar';

interface Comando {
  evento: Readonly<ReplayEvent>;
  corpo: string;
  perfil: Perfil;
  /** Índice do passo no roteiro (revisões pertencem ao passo que gerou a pendência). */
  passo: number;
}

export interface Registro {
  evento: Readonly<ReplayEvent>;
  perfil: Perfil;
  passo: number;
  tentativas: number;
  duplicado: boolean;
  estado: VisitState;
}

export interface Execucao {
  runId: string;
  cenario: CenarioId;
  roteiro: readonly Passo[];
  situacao: Situacao;
  /** Último estado confirmado pela API; null antes da abertura. */
  estado: VisitState | null;
  registros: readonly Registro[];
  proximoPasso: number | null;
  passoAtual: number;
  comando: Comando | null;
  /** Envios do comando atual, somando os reenvios manuais. */
  tentativa: number;
  /** Evidência lida pelo revisor. Sem ela não há decisão. */
  evidencia: VisitState | null;
  consultando: boolean;
  mensagem: string;
}

const acharPasso = (roteiro: readonly Passo[], desde: number): number | null => {
  const i = roteiro.findIndex((p, k) => k >= desde && p.acao);
  return i < 0 ? null : i;
};

export class ControleExecucao {
  private atual: Execucao | null = null;
  private readonly ouvintes = new Set<() => void>();

  constructor(
    readonly api: RetailApi,
    private readonly gerarId: () => string = novoRunId,
  ) {}

  assinar = (f: () => void) => {
    this.ouvintes.add(f);
    return () => void this.ouvintes.delete(f);
  };
  ler = () => this.atual;

  private get ocupado() {
    return this.atual?.situacao === 'enviando' || !!this.atual?.consultando;
  }

  private mudar(p: Partial<Execucao>) {
    this.atual = { ...this.atual!, ...p };
    this.ouvintes.forEach((f) => f());
  }

  /** Só prepara a execução. Nada é gravado até o primeiro comando. */
  iniciar(cenario: CenarioId): boolean {
    if (this.ocupado) return false;
    const roteiro = criarRoteiro(cenario);
    const runId = this.gerarId();
    this.atual = {
      runId, cenario, roteiro, situacao: 'pronta', estado: null, registros: [],
      proximoPasso: acharPasso(roteiro, 0), passoAtual: 0, comando: null, tentativa: 0,
      evidencia: null, consultando: false, mensagem: `Execução ${runId} pronta. Nada foi gravado ainda.`,
    };
    this.mudar({});
    return true;
  }

  async avancar(): Promise<void> {
    const x = this.atual;
    if (!x || x.situacao !== 'pronta' || this.ocupado || x.proximoPasso === null) return;
    const acao = x.roteiro[x.proximoPasso].acao!;
    await this.enviar(this.montar(acao, 'edge', x.proximoPasso));
  }

  /** O revisor lê a pendência na API antes de decidir. */
  async consultarEvidencia(): Promise<void> {
    if (this.atual?.situacao !== 'revisao' || this.ocupado) return;
    await this.consultar((estado) => {
      if (estado.pending) this.mudar({ estado, evidencia: estado, mensagem: 'Evidência carregada. Aguardando decisão do revisor.' });
      else this.adotar(estado, 'A pendência já foi resolvida por outro revisor. Estado da API adotado.');
    });
  }

  /** Chamado somente por ação humana no painel do revisor. */
  async decidir(decisao: Decisao): Promise<void> {
    const x = this.atual;
    if (!x || x.situacao !== 'revisao' || this.ocupado || !x.evidencia) return;
    await this.enviar(this.montar({ kind: 'revisar', decisao }, 'revisor', x.passoAtual));
  }

  /** Repete o comando sem retorno: mesmo ID, mesmo corpo. */
  async reenviar(): Promise<void> {
    const x = this.atual;
    if (x?.situacao !== 'fora_sincronia' || this.ocupado || !x.comando) return;
    await this.enviar(x.comando, x.tentativa);
  }

  /** Após 409, lê o estado da API e decide se há continuação segura. */
  async reconciliar(): Promise<void> {
    const x = this.atual;
    if (x?.situacao !== 'suspensa' || this.ocupado || !x.comando) return;
    const { evento } = x.comando;
    await this.consultar((estado) => {
      if (evento.kind === 'revisar' && estado.pending)
        this.mudar({ situacao: 'revisao', estado, evidencia: estado, comando: null, mensagem: 'A pendência continua aberta. Escolha outra decisão.' });
      else if (evento.kind === 'revisar' && estado.seq >= evento.seq)
        this.adotar(estado, 'A pendência já tinha sido resolvida. Estado da API adotado, sem nova revisão.');
      else
        this.mudar({
          situacao: 'interrompida', estado,
          mensagem: `A API está na sequência ${estado.seq} e não aceitou ${evento.id}. Inicie outra execução.`,
        });
    });
  }

  private montar(acao: Omit<ReplayEvent, 'id' | 'session' | 'seq'>, perfil: Perfil, passo: number): Comando {
    const x = this.atual!;
    const seq = (x.estado?.seq ?? 0) + 1;
    const evento = Object.freeze({ id: `${x.runId}-${seq}`, session: x.runId, seq, ...acao });
    return Object.freeze({ evento, corpo: JSON.stringify(evento), perfil, passo });
  }

  private async enviar(comando: Comando, anteriores = 0): Promise<void> {
    const { evento, corpo, perfil, passo } = comando;
    this.mudar({ situacao: 'enviando', comando, passoAtual: passo, tentativa: anteriores + 1, mensagem: `Enviando ${evento.id}…` });
    try {
      const r = await this.api.enviarEvento(corpo, perfil, (n) => {
        if (n > 1) this.mudar({ tentativa: anteriores + n, mensagem: `Sem retorno. Repetindo ${evento.id}, tentativa ${n} de 3.` });
      });
      const registro: Registro = { evento, perfil, passo, tentativas: anteriores + r.tentativas, duplicado: r.duplicado, estado: r.estado };
      this.mudar({ registros: [...this.atual!.registros, registro] });
      this.adotar(
        r.estado,
        r.duplicado ? `${evento.id} já estava gravado. Nenhuma unidade foi somada de novo.` : `${evento.id} confirmado pela API.`,
      );
    } catch (e) {
      this.falhar(e, evento.id);
    }
  }

  /** A API é a fonte do estado: a situação seguinte depende só do que ela devolveu. */
  private adotar(estado: VisitState, mensagem: string) {
    const x = this.atual!;
    const comum = { estado, comando: null, evidencia: null, tentativa: 0 };
    if (estado.closed) return this.mudar({ ...comum, situacao: 'encerrada', proximoPasso: null, mensagem: `${mensagem} Visita encerrada.` });
    if (estado.pending)
      return this.mudar({ ...comum, situacao: 'revisao', mensagem: `${mensagem} Há uma pendência: o revisor precisa decidir.` });
    this.mudar({ ...comum, situacao: 'pronta', proximoPasso: acharPasso(x.roteiro, x.passoAtual + 1), mensagem });
  }

  private falhar(e: unknown, id: string) {
    const erro = e instanceof ApiError ? e : new ApiError('resposta', null, String(e));
    const http = erro.status === null ? '' : ` (HTTP ${erro.status})`;
    if (erro.tipo === 'transitoria' || erro.tipo === 'resposta')
      this.mudar({
        situacao: 'fora_sincronia',
        mensagem: `Fora de sincronia após ${erro.tentativas} tentativa(s) de ${id}: ${erro.detalhe}${http}. A API pode ou não ter gravado.`,
      });
    else if (erro.tipo === 'conflito')
      this.mudar({ situacao: 'suspensa', mensagem: `Conflito em ${id}${http}: ${erro.detalhe}. Reconcilie antes de seguir.` });
    else if (erro.tipo === 'acesso')
      this.mudar({ situacao: 'interrompida', mensagem: `Acesso negado ou sessão invisível em ${id}${http}. Nenhum outro perfil foi tentado.` });
    else this.mudar({ situacao: 'interrompida', mensagem: `Campo recusado em ${id}${http}: ${erro.detalhe}. Sem nova tentativa.` });
  }

  private async consultar(usar: (estado: VisitState) => void): Promise<void> {
    this.mudar({ consultando: true, mensagem: 'Consultando a API…' });
    try {
      const estado = await this.api.consultarSessao(this.atual!.runId);
      this.mudar({ consultando: false });
      usar(estado);
    } catch (e) {
      const erro = e instanceof ApiError ? e : new ApiError('resposta', null, String(e));
      const http = erro.status === null ? '' : ` (HTTP ${erro.status})`;
      if (erro.tipo === 'acesso')
        this.mudar({ consultando: false, situacao: 'interrompida', mensagem: `Sessão inacessível${http}. Nenhum outro perfil foi tentado.` });
      else this.mudar({ consultando: false, mensagem: `Consulta falhou${http}: ${erro.detalhe}. Tente consultar de novo.` });
    }
  }
}
