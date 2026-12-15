import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, type Perfil, type RetailApi } from '../../services/retailApi';

export interface Consulta<T> {
  dados: T | null;
  /** Motivo da última falha. Com dados antigos na tela, eles estão atrasados. */
  erro: string | null;
  recarregar(): void;
}

/** Lê uma rota GET e, com intervalo, repete. Nunca deixa uma resposta antiga substituir a da rota atual. */
export function useConsulta<T>(
  api: RetailApi, rota: string | null, perfil: Perfil, ler: (v: unknown) => T | null, intervaloMs: (d: T | null) => number | null,
): Consulta<T> {
  const [estado, setEstado] = useState<{ rota: string | null; dados: T | null; erro: string | null }>({ rota, dados: null, erro: null });
  const [vez, setVez] = useState(0);
  const intervalo = useRef(intervaloMs);
  intervalo.current = intervaloMs;
  useEffect(() => {
    if (!rota) return;
    let vivo = true;
    let timer: ReturnType<typeof setTimeout>;
    const buscar = async () => {
      let dados: T | null = null;
      let erro: string | null = null;
      try {
        dados = ler(await api.pedirJson(rota, perfil));
        if (!dados) erro = 'resposta fora do contrato';
      } catch (e) {
        erro = e instanceof ApiError && e.status ? `${e.detalhe} (HTTP ${e.status})` : e instanceof Error ? e.message : String(e);
      }
      if (!vivo) return;
      setEstado((x) => ({ rota, dados: dados ?? (x.rota === rota ? x.dados : null), erro }));
      const ms = intervalo.current(dados);
      if (ms !== null) timer = setTimeout(() => void buscar(), ms);
    };
    void buscar();
    return () => {
      vivo = false;
      clearTimeout(timer);
    };
  }, [api, rota, perfil, ler, vez]);
  const recarregar = useCallback(() => setVez((v) => v + 1), []);
  const atual = estado.rota === rota;
  return { dados: atual ? estado.dados : null, erro: atual ? estado.erro : null, recarregar };
}

export interface Comando {
  situacao: 'livre' | 'enviando' | 'sem_retorno';
  /** O que está em andamento, para a tela saber onde mostrar o reenvio. */
  alvo: string | null;
  mensagem: string;
  enviar(alvo: string, corpo: object, sucesso: string): Promise<void>;
  reenviar(): Promise<void>;
}

/** Um comando por vez, só por ação de uma pessoa. Sem retorno, só o mesmo corpo pode ser reenviado. */
export function useComando(api: RetailApi, rota: string, perfil: Perfil, aoGravar: () => void): Comando {
  const [x, setX] = useState<Pick<Comando, 'situacao' | 'alvo' | 'mensagem'>>({ situacao: 'livre', alvo: null, mensagem: '' });
  const atual = useRef<{ alvo: string; corpo: string; sucesso: string } | null>(null);
  const emVoo = useRef(false);

  const mandar = async () => {
    const c = atual.current;
    if (!c || emVoo.current) return;
    emVoo.current = true;
    setX({ situacao: 'enviando', alvo: c.alvo, mensagem: 'Enviando…' });
    try {
      await api.pedirJson(rota, perfil, c.corpo);
      atual.current = null;
      setX({ situacao: 'livre', alvo: null, mensagem: c.sucesso });
      aoGravar();
    } catch (e) {
      const erro = e instanceof ApiError ? e : new ApiError('resposta', null, String(e));
      if (erro.tipo === 'transitoria' || erro.tipo === 'resposta') {
        setX({ situacao: 'sem_retorno', alvo: c.alvo, mensagem: 'Sem retorno da API. O comando pode ou não ter sido gravado.' });
      } else {
        atual.current = null;
        setX({ situacao: 'livre', alvo: null, mensagem: `Recusado (HTTP ${erro.status}): ${erro.detalhe}.` });
        aoGravar();
      }
    } finally {
      emVoo.current = false;
    }
  };
  return {
    ...x,
    enviar: async (alvo, corpo, sucesso) => {
      if (atual.current) return;
      atual.current = { alvo, corpo: JSON.stringify(corpo), sucesso };
      await mandar();
    },
    reenviar: mandar,
  };
}
