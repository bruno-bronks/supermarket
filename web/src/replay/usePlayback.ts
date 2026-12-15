import { useCallback, useEffect, useRef, useState } from 'react';
import { initialPlayback, pause, play, seek, setSpeed, timeAt, type PlaybackState, type Speed } from './playback';

/**
 * Liga o relógio puro ao requestAnimationFrame. Em aba oculta pausa e sinaliza
 * (hiddenPause) para o operador. Nunca faz requisições.
 */
export function usePlayback(end: number) {
  const [state, setState] = useState<PlaybackState>(() => initialPlayback(end));
  const [t, setT] = useState(0);
  const [hiddenPause, setHiddenPause] = useState(false);
  const ref = useRef(state);
  ref.current = state;

  const update = useCallback((fn: (s: PlaybackState, now: number) => PlaybackState) => {
    const now = performance.now();
    const next = fn(ref.current, now);
    ref.current = next;
    setState(next);
    setT(timeAt(next, now));
  }, []);

  useEffect(() => {
    if (!state.playing) return;
    let raf = 0;
    const tick = () => {
      const now = performance.now();
      const cur = timeAt(ref.current, now);
      setT(cur);
      if (cur >= ref.current.end) {
        const stopped = pause(ref.current, now);
        ref.current = stopped;
        setState(stopped);
        return;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [state.playing]);

  useEffect(() => {
    const onVis = () => {
      if (document.hidden && ref.current.playing) {
        update(pause);
        setHiddenPause(true);
      }
    };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, [update]);

  return {
    t,
    playing: state.playing,
    speed: state.speed,
    hiddenPause,
    play: () => {
      setHiddenPause(false);
      update(play);
    },
    pause: () => update(pause),
    toggle: () => {
      setHiddenPause(false);
      update((s, now) => (s.playing ? pause(s, now) : play(s, now)));
    },
    setSpeed: (v: Speed) => update((s, now) => setSpeed(s, v, now)),
    seek: (ms: number) => update((s, now) => seek(s, ms, now)),
    restart: () => {
      setHiddenPause(false);
      update((s, now) => seek(pause(s, now), 0, now));
    },
  };
}
