import { useEffect, useRef, useState } from 'react';

/** Relógio da cena: avança até `limite` e espera ali, retomando sozinho quando o limite cresce. */
export function useRelogio(limite: number) {
  const [t, setT] = useState(0);
  const [tocando, setTocando] = useState(true);
  const [velocidade, setVelocidade] = useState(4);
  const ref = useRef({ t: 0, limite, velocidade });
  ref.current.limite = limite;
  ref.current.velocidade = velocidade;

  const ir = (ms: number) => {
    ref.current.t = ms;
    setT(ms);
  };
  const noLimite = t >= limite;
  useEffect(() => {
    if (!tocando || noLimite) return;
    let antes: number | null = null;
    let raf = requestAnimationFrame(function quadro(agora) {
      const r = ref.current;
      const dt = antes === null ? 0 : Math.min(agora - antes, 250);
      antes = agora;
      r.t = Math.min(r.limite, r.t + dt * r.velocidade);
      setT(r.t);
      raf = requestAnimationFrame(quadro);
    });
    return () => cancelAnimationFrame(raf);
  }, [tocando, noLimite]);
  return { t, tocando, setTocando, velocidade, setVelocidade, ir };
}
