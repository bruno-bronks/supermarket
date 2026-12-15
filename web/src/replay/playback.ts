// Relógio de reprodução puro. `now` vem de performance.now() (monotônico).
export const SPEEDS = [0.5, 1, 2, 4] as const;
export type Speed = (typeof SPEEDS)[number];

export interface PlaybackState {
  readonly playing: boolean;
  readonly speed: Speed;
  /** Tempo do replay (ms) no instante da âncora. */
  readonly anchorT: number;
  /** Relógio monotônico (ms) no instante da âncora. */
  readonly anchorNow: number;
  readonly end: number;
}

const clamp = (t: number, end: number) => Math.min(Math.max(t, 0), end);

export const initialPlayback = (end: number): PlaybackState => ({
  playing: false,
  speed: 1,
  anchorT: 0,
  anchorNow: 0,
  end,
});

export function timeAt(s: PlaybackState, now: number): number {
  if (!s.playing) return s.anchorT;
  return clamp(s.anchorT + (now - s.anchorNow) * s.speed, s.end);
}

export function play(s: PlaybackState, now: number): PlaybackState {
  if (s.playing) return s;
  const t = s.anchorT >= s.end ? 0 : s.anchorT;
  return { ...s, playing: true, anchorT: t, anchorNow: now };
}

export function pause(s: PlaybackState, now: number): PlaybackState {
  return s.playing ? { ...s, playing: false, anchorT: timeAt(s, now), anchorNow: now } : s;
}

export function setSpeed(s: PlaybackState, speed: Speed, now: number): PlaybackState {
  return { ...s, speed, anchorT: timeAt(s, now), anchorNow: now };
}

export function seek(s: PlaybackState, t: number, now: number): PlaybackState {
  return { ...s, anchorT: clamp(t, s.end), anchorNow: now };
}
