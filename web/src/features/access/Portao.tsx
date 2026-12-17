import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { definirSessao, LABORATORIO, lerSessao, observarUso, SESSAO_MUDOU, vinculoAtivo, type Papel, type Sessao } from '../../services/sessao';

const RELEITURA_MS = 60_000;
const Contexto = createContext<{ sessao: Sessao; reler(): Promise<void> }>({ sessao: LABORATORIO, reler: async () => {} });
export const useSessao = () => useContext(Contexto);

/**
 * Envolve os modos que usam a API. Em laboratorio, ou sem resposta da API, não muda nada:
 * cada tela já mostra a própria falha. Em piloto, só abre com sessão e papel compatível.
 */
export function Portao({ papeis, children }: { papeis: readonly Papel[] | 'todos'; children: ReactNode }) {
  const [sessao, setSessao] = useState<Sessao | null>(null);
  const reler = useCallback(async () => {
    let s: Sessao | null = null;
    try {
      const r = await fetch('/v1/auth/session', { cache: 'no-store' });
      if (r.ok) s = lerSessao(await r.json());
    } catch {
      // Sem resposta: fica valendo o que já estava na tela.
    }
    // Uma falha passageira não encerra nem troca a sessão que já estava na tela.
    setSessao((antes) => {
      const nova = s ?? antes ?? LABORATORIO;
      definirSessao(nova);
      return nova;
    });
  }, []);
  useEffect(() => {
    const avisar = () => void reler();
    const soltar = observarUso();
    addEventListener(SESSAO_MUDOU, avisar);
    avisar();
    return () => {
      soltar();
      removeEventListener(SESSAO_MUDOU, avisar);
    };
  }, [reler]);
  const piloto = sessao?.modo === 'piloto';
  useEffect(() => {
    if (!piloto) return;
    const timer = setInterval(() => void reler(), RELEITURA_MS);
    return () => clearInterval(timer);
  }, [piloto, reler]);

  if (!sessao) return <p className="scene-fallback">Verificando o acesso…</p>;
  const v = vinculoAtivo(sessao);
  const abre = sessao.modo === 'laboratorio' || papeis === 'todos' || (v && papeis.includes(v.papel));
  return (
    <Contexto.Provider value={{ sessao, reler }}>
      {abre ? children : (
        <main id="main" className="ops">
          <section className="panel" aria-labelledby="sem-acesso">
            <h1 id="sem-acesso"><span aria-hidden="true">⛔</span> Sem acesso a esta área</h1>
            <p>
              {!sessao.autenticado ? 'Entre para continuar.'
                : !papeis.length ? 'O simulador só funciona no modo laboratorio.'
                  : !v ? 'Nenhum vínculo está em uso.'
                    : `Esta área exige o papel ${papeis.join(', ')}. Vínculo em uso: ${v.papel}.`}
            </p>
            <a className="btn btn-primary" href="/?modo=acesso">Ir para Acesso</a>
          </section>
        </main>
      )}
    </Contexto.Provider>
  );
}
