import { useCallback, useEffect, useRef, useState } from 'react';

/** Anima o relógio virtual até um instante. Com a aba oculta o navegador suspende o rAF e nada é enviado. */
export function usePercurso(inicial: number) {
  const [t, setT] = useState(inicial);
  const [andando, setAndando] = useState(false);
  const tRef = useRef(inicial);
  const raf = useRef(0);

  const ir = useCallback((ms: number) => {
    tRef.current = ms;
    setT(ms);
  }, []);

  const cancelar = useCallback(() => {
    cancelAnimationFrame(raf.current);
    raf.current = 0;
    setAndando(false);
  }, []);

  const andarAte = useCallback(
    (alvo: number, velocidade: number, imediato: boolean, aoChegar: () => void) => {
      if (raf.current) return;
      if (imediato || alvo <= tRef.current) {
        ir(Math.max(alvo, tRef.current));
        aoChegar();
        return;
      }
      let antes: number | null = null;
      const quadro = (agora: number) => {
        // Limita o salto após uma suspensão para o avatar não se teleportar.
        const dt = antes === null ? 0 : Math.min(agora - antes, 250);
        antes = agora;
        ir(Math.min(alvo, tRef.current + dt * velocidade));
        if (tRef.current >= alvo) {
          raf.current = 0;
          setAndando(false);
          aoChegar();
        } else raf.current = requestAnimationFrame(quadro);
      };
      setAndando(true);
      raf.current = requestAnimationFrame(quadro);
    },
    [ir],
  );

  useEffect(() => () => {
    cancelAnimationFrame(raf.current);
    raf.current = 0;
  }, []);
  return { t, andando, ir, andarAte, cancelar };
}
