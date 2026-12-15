// Única fonte de dados do S1: arquivos de exemplo importados no build.
// Não há fetch nem POST: o replay é somente leitura.
import lojaRaw from '../../examples/loja.json';
import replayRaw from '../../examples/replay.json';
import { parseReplay, parseStore } from './replay/reader';
import { ReplayError, type Replay } from './replay/types';

export type LoadResult = { ok: true; replay: Replay } | { ok: false; error: ReplayError };

export function loadReplay(): LoadResult {
  try {
    const store = parseStore(lojaRaw, 'examples/loja.json');
    return { ok: true, replay: parseReplay(replayRaw, store, 'examples/replay.json') };
  } catch (e) {
    if (e instanceof ReplayError) return { ok: false, error: e };
    return { ok: false, error: new ReplayError('examples/replay.json', null, String(e)) };
  }
}
