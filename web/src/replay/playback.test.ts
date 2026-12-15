import { describe, expect, it } from 'vitest';
import { initialPlayback, pause, play, seek, setSpeed, timeAt, SPEEDS } from './playback';

const END = 27500;

describe('relógio de reprodução', () => {
  it('começa parado em 0', () => {
    const s = initialPlayback(END);
    expect(timeAt(s, 123456)).toBe(0);
    expect(s.playing).toBe(false);
  });

  it('avança pelo relógio monotônico multiplicado pela velocidade', () => {
    const s = play(initialPlayback(END), 1000);
    expect(timeAt(s, 2000)).toBe(1000);
    const fast = setSpeed(s, 4, 2000);
    expect(timeAt(fast, 2500)).toBe(3000);
  });

  it('pausa congela o tempo acumulado e retoma redefinindo a âncora', () => {
    let s = play(initialPlayback(END), 0);
    s = pause(s, 5000);
    expect(timeAt(s, 60000)).toBe(5000);
    s = play(s, 60000);
    expect(timeAt(s, 60500)).toBe(5500);
  });

  it('para no último quadro', () => {
    const s = play(initialPlayback(END), 0);
    expect(timeAt(s, 99999)).toBe(END);
  });

  it('busca para trás e para frente com limites', () => {
    const s = play(initialPlayback(END), 0);
    const back = seek(s, 3000, 10000);
    expect(timeAt(back, 10000)).toBe(3000);
    expect(timeAt(seek(s, -5, 0), 0)).toBe(0);
    expect(timeAt(seek(s, 1e9, 0), 0)).toBe(END);
  });

  it('play no fim reinicia do começo', () => {
    const s = play(seek(initialPlayback(END), END, 0), 100);
    expect(timeAt(s, 100)).toBe(0);
  });

  it('oferece 0,5×, 1×, 2× e 4×', () => {
    expect(SPEEDS).toEqual([0.5, 1, 2, 4]);
  });
});
