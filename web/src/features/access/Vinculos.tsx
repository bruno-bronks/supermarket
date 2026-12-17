import { useCallback, useState } from 'react';
import type { RetailApi } from '../../services/retailApi';
import { AREAS, type Area, type Papel, type Vinculo } from '../../services/sessao';
import { Retorno } from '../operations/comum';
import { useComando, useConsulta } from '../operations/useApi';
import { nomeVinculo } from './AcessoApp';

interface Pessoa {
  id: string;
  nome: string;
  email: string;
  vinculos: Omit<Vinculo, 'loja'>[];
}
interface Lista {
  loja: string;
  pessoas: Pessoa[];
}
const PAPEIS: Papel[] = ['gestor', 'revisor', 'repositor', 'aprovador', 'administrador'];

function lerLista(v: unknown): Lista | null {
  const x = v as Lista | null;
  return x && typeof x.loja === 'string' && Array.isArray(x.pessoas) && x.pessoas.every((p) => typeof p.id === 'string' && Array.isArray(p.vinculos)) ? x : null;
}

export function PainelVinculos({ api, eu }: { api: RetailApi; eu: string }) {
  const q = useConsulta(api, '/v1/access', 'gestor', lerLista, useCallback(() => 5000, []));
  return (
    <section className="panel" aria-labelledby="vinc-title">
      <h2 id="vinc-title">Pessoas e vínculos{q.dados && ` • loja ${q.dados.loja}`}</h2>
      <p className="hint">Mostra quem tem acesso a esta loja e quem entrou e ainda não tem acesso algum. Confirme o código com a própria pessoa antes de dar acesso.</p>
      {q.erro && <p role="alert"><span aria-hidden="true">⚠</span> {q.erro}.</p>}
      <ul className="ops-cards">
        {q.dados?.pessoas.map((p) => <Cartao key={p.id} p={p} api={api} proprio={p.id === eu} recarregar={q.recarregar} />)}
      </ul>
    </section>
  );
}

function Cartao({ p, api, proprio, recarregar }: { p: Pessoa; api: RetailApi; proprio: boolean; recarregar(): void }) {
  const [papel, setPapel] = useState<Papel>('gestor');
  const [area, setArea] = useState<Area>('operacao');
  const comando = useComando(api, '/v1/access', 'gestor', recarregar);
  const livre = comando.situacao === 'livre';
  return (
    <li className="panel">
      <h3>{p.nome || 'Sem nome'}</h3>
      <p className="ac-dados">{p.email || 'sem e-mail'}<br /><code>{p.id}</code></p>
      {p.vinculos.length === 0 && <p><span className="badge badge-warn"><span aria-hidden="true">?</span> Sem acesso</span></p>}
      <ul className="cart-items">
        {p.vinculos.map((v) => <ItemVinculo key={v.id} v={v} api={api} nome={p.nome} proprio={proprio} recarregar={recarregar} />)}
      </ul>
      {proprio ? <p className="hint">Ninguém altera os próprios vínculos.</p> : (
        <form
          className="playback-row ac-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (livre) void comando.enviar(p.id, { pessoa: p.id, papel, area: papel === 'aprovador' ? area : null }, 'Acesso gravado.');
          }}
        >
          <label className="field">
            Papel
            <select value={papel} disabled={!livre} onChange={(e) => setPapel(e.currentTarget.value as Papel)}>
              {PAPEIS.map((x) => <option key={x} value={x}>{x}</option>)}
            </select>
          </label>
          {papel === 'aprovador' && (
            <label className="field">
              Área
              <select value={area} disabled={!livre} onChange={(e) => setArea(e.currentTarget.value as Area)}>
                {(Object.keys(AREAS) as Area[]).map((a) => <option key={a} value={a}>{AREAS[a]}</option>)}
              </select>
            </label>
          )}
          <button type="submit" className="btn" disabled={!livre}>Dar acesso</button>
        </form>
      )}
      <Retorno comando={comando} />
    </li>
  );
}

function ItemVinculo({ v, api, nome, proprio, recarregar }: { v: Omit<Vinculo, 'loja'>; api: RetailApi; nome: string; proprio: boolean; recarregar(): void }) {
  const comando = useComando(api, `/v1/access/${encodeURIComponent(v.id)}/revoke`, 'gestor', recarregar);
  return (
    <li>
      <span>{nomeVinculo(v)}</span>
      {!proprio && (
        <button
          type="button" className="linklike" disabled={comando.situacao === 'enviando'} aria-label={`Retirar ${nomeVinculo(v)} de ${nome || 'pessoa sem nome'}`}
          onClick={() => void (comando.situacao === 'sem_retorno' ? comando.reenviar() : comando.enviar(v.id, {}, 'Acesso retirado.'))}
        >
          {comando.situacao === 'sem_retorno' ? 'Sem retorno. Repetir' : 'Retirar'}
        </button>
      )}
    </li>
  );
}
