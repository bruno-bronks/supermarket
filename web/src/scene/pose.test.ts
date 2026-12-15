// @vitest-environment node
import { describe, expect, it } from 'vitest';
import replayRaw from '../../../examples/replay.json';
import lojaRaw from '../../../examples/loja.json';
import { parseReplay, parseStore } from '../replay/reader';
import { avatarPose } from './pose';

const store = parseStore(lojaRaw, 'loja.json');
const { frames } = parseReplay(replayRaw, store, 'replay.json');
const pose = (t: number) => avatarPose(frames, t, store);

describe('avatarPose', () => {
  it('posição em 750 ms é [1,5; 7,5]', () => {
    const p = pose(750);
    expect([p.x, p.z]).toEqual([1.5, 7.5]);
    expect(p.walking).toBe(true);
  });

  it('mantém os pés parados durante a espera em A (5000–8500 ms)', () => {
    const ref = pose(5000);
    for (const t of [5000, 5500, 6000, 7000, 8000, 8499]) {
      const p = pose(t);
      expect(p.walking).toBe(false);
      expect(p.stride).toBe(ref.stride);
      expect([p.x, p.z]).toEqual([2, 4]);
    }
  });

  it('a passada varia enquanto anda', () => {
    expect(pose(2000).stride).not.toBeCloseTo(pose(2400).stride, 3);
  });

  it('volta o tronco para a gôndola A (+X) em t=6000', () => {
    const { yaw } = pose(6000);
    expect(Math.sin(yaw)).toBeCloseTo(1, 6);
    expect(Math.cos(yaw)).toBeCloseTo(0, 6);
  });

  it('anda de frente para o deslocamento (−Z entre 1500 e 5000)', () => {
    const { yaw } = pose(3000);
    expect(Math.cos(yaw)).toBeCloseTo(-1, 6);
  });

  it('alcance vale 1 nos eventos observar e 0 fora da janela', () => {
    expect(pose(5000).reach).toBe(1);
    expect(pose(17500).reach).toBe(1);
    expect(pose(12000).reach).toBe(0);
    expect(pose(12000).reachTarget).toBeNull();
  });

  it('alcance sobe antes e desce depois do evento', () => {
    expect(pose(4750).reach).toBeGreaterThan(0);
    expect(pose(4750).reach).toBeLessThan(1);
    expect(pose(5250).reach).toBeGreaterThan(0);
    expect(pose(5600).reach).toBe(0);
  });

  it('alvo do alcance fica na face da gôndola voltada ao cliente', () => {
    expect(pose(5000).reachTarget).toEqual([2.5, 1.1, 4]);
    expect(pose(17500).reachTarget).toEqual([5.5, 1.1, 4]);
  });
});
