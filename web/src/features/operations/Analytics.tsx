import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { formatSeconds, nomeProduto } from '../../replay/format';
import type { Indicadores, RetailApi } from '../../services/retailApi';
import { MOTIVO } from '../runs/Decisao';
import type { Motivo, ResumoExecucao } from '../runs/contrato';
import { hora, Leitura, rotaDe } from './comum';
import { lerAnalise, type Analise, type Taxa } from './contrato';
import { gerarCsv } from './csv';
import { LegendaMapa, MapaCalor } from './MapaCalor';
import { useConsulta } from './useApi';

const pct = (v: number) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`;
const taxa = (t: Taxa) => (t.valor === null ? 'sem amostra' : `${pct(t.valor)} (${t.numerador} de ${t.denominador})`);
const comSinal = (n: number) => (n > 0 ? `+${n}` : String(n));
const tempo = (ms: number, total: number) => (total ? `${formatSeconds(ms)} (${pct(ms / total)})` : 'sem amostra');

interface Filtro { de: string; ate: string; zona: string }

/** Segundos digitados viram a consulta; texto inválido devolve null. */
export function montarConsulta({ de, ate, zona }: Filtro): string | null {
  const s = (v: string) => (v === '' ? null : /^\d{1,6}$/.test(v) ? Number(v) * 1000 : NaN);
  const a = s(de);
  const b = s(ate);
  if (Number.isNaN(a) || Number.isNaN(b) || (b !== null && b <= (a ?? 0))) return null;
  const q = new URLSearchParams();
  if (a) q.set('de_ms', String(a));
  if (b) q.set('ate_ms', String(b));
  if (zona) q.set('zona', zona);
  return q.size ? `?${q}` : '';
}

/** Condições diferentes entre as execuções, que impedem atribuir a diferença a uma causa. */
export function diferencas(a: Analise, b: Analise): string[] {
  const lista = (o: Analise['origem']) => ({ ...o.parametros, semente: o.semente, pausa: o.pausa }) as Record<string, unknown>;
  const [x, y] = [lista(a.origem), lista(b.origem)];
  return [...new Set([...Object.keys(x), ...Object.keys(y)])].filter((k) => JSON.stringify(x[k]) !== JSON.stringify(y[k]));
}

export function PainelAnalytics({ api, runId, lista }: { api: RetailApi; runId: string; lista: readonly ResumoExecucao[] }) {
  const [filtro, setFiltro] = useState<Filtro>({ de: '', ate: '', zona: '' });
  const [outra, setOutra] = useState('');
  const consulta = montarConsulta(filtro);
  const intervalo = useCallback((d: Analise | null) => (d?.origem.situacao === 'encerrada' ? null : 5000), []);
  const rota = (id: string) => (id && consulta !== null ? `${rotaDe(id)}/analytics${consulta}` : null);
  const a = useConsulta(api, rota(runId), 'gestor', lerAnalise, intervalo);
  const b = useConsulta(api, rota(outra), 'gestor', lerAnalise, intervalo);
  const colunas = [a.dados, outra ? b.dados : null].filter((x): x is Analise => !!x);
  const mudar = (p: Partial<Filtro>) => setFiltro((f) => ({ ...f, ...p }));

  const baixar = () => {
    const url = URL.createObjectURL(new Blob([gerarCsv(colunas)], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `analytics-${colunas.map((c) => c.origem.id).join('-x-')}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      <section className="panel" aria-labelledby="an-title">
        <h2 id="an-title">Analytics</h2>
        <div className="playback-row ops-filtros">
          <label className="field">De (s)<input type="text" inputMode="numeric" value={filtro.de} onChange={(e) => mudar({ de: e.currentTarget.value })} /></label>
          <label className="field">Até (s)<input type="text" inputMode="numeric" value={filtro.ate} placeholder="fim" onChange={(e) => mudar({ ate: e.currentTarget.value })} /></label>
          <label className="field">
            Zona
            <select value={filtro.zona} onChange={(e) => mudar({ zona: e.currentTarget.value })}>
              <option value="">Todas</option><option>A</option><option>B</option><option>M</option>
            </select>
          </label>
          <label className="field">
            Comparar com
            <select value={outra} onChange={(e) => setOutra(e.currentTarget.value)}>
              <option value="">Nenhuma</option>
              {lista.filter((r) => r.run_id !== runId).map((r) => <option key={r.run_id} value={r.run_id}>{r.id}</option>)}
            </select>
          </label>
          <button type="button" className="btn" disabled={!colunas.length} onClick={baixar}>Exportar CSV</button>
        </div>
        {consulta === null && <p role="alert">Período inválido. Use segundos inteiros, com o fim depois do início.</p>}
        <p className="hint">O período usa o tempo virtual da execução. No funil entram as visitas abertas dentro dele.</p>
        <Leitura lidaEm={a.dados?.origem.lida_em ?? null} erro={a.erro ?? (outra ? b.erro : null)} />
        {colunas.length === 2 && (
          <p><span aria-hidden="true">⚖</span> Execuções lado a lado, nunca somadas. {diferencas(colunas[0], colunas[1]).length
            ? `Condições diferentes: ${diferencas(colunas[0], colunas[1]).join(', ')}. A comparação não prova causa.`
            : 'Mesmas condições e mesma semente.'}</p>
        )}
      </section>
      {!!colunas.length && <Resultado colunas={colunas} />}
      <Avulsas api={api} />
    </>
  );
}

type Linha = [rotulo: string, valor: (a: Analise) => ReactNode];

function Tabela({ id, titulo, colunas, linhas, nota }: { id: string; titulo: string; colunas: readonly Analise[]; linhas: Linha[]; nota?: string }) {
  return (
    <section className="panel" aria-labelledby={id}>
      <h2 id={id}>{titulo}</h2>
      <div className="table-wrap" tabIndex={0} role="region" aria-labelledby={id}>
        <table className="replay-table">
          <thead><tr><th scope="col">Medida</th>{colunas.map((c) => <th key={c.origem.run_id} scope="col">{c.origem.id}</th>)}</tr></thead>
          <tbody>
            {linhas.map(([rotulo, valor]) => (
              <tr key={rotulo}><th scope="row">{rotulo}</th>{colunas.map((c) => <td key={c.origem.run_id}>{valor(c)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {nota && <p className="hint">{nota}</p>}
    </section>
  );
}

function Resultado({ colunas }: { colunas: Analise[] }) {
  const maximo = Math.max(...colunas.map((c) => c.mapa.maximo));
  const skus = colunas[0].funil.map((f) => f.sku);
  const f = (a: Analise, sku: string) => a.funil.find((x) => x.sku === sku)!;
  const d = (a: Analise, sku: string) => a.disponibilidade.find((x) => x.sku === sku)!;
  const r = (a: Analise, sku: string) => a.reposicao.find((x) => x.sku === sku)!;
  const avisos = colunas.flatMap((c) => c.avisos.map((x) => (colunas.length > 1 ? `${c.origem.id}: ${x}` : x)));
  const sugestoes = colunas.flatMap((c) => c.sugestoes.map((s) => ({ ...s, de: c.origem.id })));
  return (
    <div className="ops-grade">
      <Tabela
        id="or-title" titulo="Origem dos dados" colunas={colunas} nota={avisos.join(' ')}
        linhas={[
          ['Fonte', (a) => `${a.origem.modo}, semente ${a.origem.semente}`],
          ['Pausa na revisão', (a) => (a.origem.pausa === 'visita' ? 'só a visita' : 'toda a execução')],
          ['Situação', (a) => `${a.origem.situacao}, ${a.origem.cursor} registros`],
          ['Visitas encerradas', (a) => a.origem.visitas_encerradas],
          ['Visitas abertas', (a) => a.origem.visitas_abertas],
          ['Duração virtual', (a) => formatSeconds(a.origem.duracao_ms)],
        ]}
      />
      {!!skus.length && (
        <Tabela
          id="fu-title" titulo="Funil por produto" colunas={colunas}
          nota="Só visitas encerradas. Conversão e desistência contam visitas; fração devolvida conta unidades."
          linhas={skus.flatMap((s): Linha[] => [
            [`${nomeProduto(s)}: conversão`, (a) => taxa(f(a, s).conversao)],
            [`${nomeProduto(s)}: desistência`, (a) => taxa(f(a, s).desistencia)],
            [`${nomeProduto(s)}: fração devolvida`, (a) => taxa(f(a, s).fracao_devolvida)],
          ])}
        />
      )}
      <Tabela
        id="di-title" titulo="Divergências e fila" colunas={colunas}
        linhas={[
          ['Leituras enviadas à revisão', (a) => taxa(a.divergencia.total)],
          ...(Object.keys(MOTIVO) as Motivo[]).map((m): Linha => [MOTIVO[m], (a) => a.divergencia.por_motivo[m]]),
          ['Na fila agora', (a) => (a.fila.mais_antiga_em ? `${a.fila.abertas}, desde ${hora(a.fila.mais_antiga_em)}` : a.fila.abertas)],
        ]}
      />
      {!!skus.length && (
        <Tabela
          id="re-title" titulo="Disponibilidade e reposição" colunas={colunas}
          nota="Ruptura também conta como abaixo do mínimo. Tempo com contagem incerta fica à parte."
          linhas={skus.flatMap((s): Linha[] => [
            [`${nomeProduto(s)}: em ruptura`, (a) => tempo(d(a, s).ruptura_ms, d(a, s).observado_ms)],
            [`${nomeProduto(s)}: abaixo do mínimo`, (a) => tempo(d(a, s).abaixo_minimo_ms, d(a, s).observado_ms)],
            [`${nomeProduto(s)}: contagem incerta`, (a) => tempo(d(a, s).incerta_ms, d(a, s).observado_ms)],
            [`${nomeProduto(s)}: repostos`, (a) => `${r(a, s).repostos} em ${r(a, s).tarefas} tarefa(s)`],
            [`${nomeProduto(s)}: diferença de contagem`, (a) => comSinal(r(a, s).diferenca)],
          ])}
        />
      )}
      <section className="panel ops-larga" aria-labelledby="ma-title">
        <h2 id="ma-title">Mapa de permanência</h2>
        <p className="hint">
          Pessoa-segundos por célula de {colunas[0].mapa.celula_m.toLocaleString('pt-BR')} m. Máximo da escala: {maximo.toLocaleString('pt-BR')}
          {colunas.length > 1 && ', a mesma nas duas execuções'}. Fonte: {colunas[0].mapa.fonte.toLowerCase()}. Estar na zona não significa olhar o produto.
        </p>
        {maximo > 0 ? (
          <>
            <LegendaMapa maximo={maximo} unidade={colunas[0].mapa.unidade} />
            <div className="heat-par">{colunas.map((c) => <MapaCalor key={c.origem.run_id} mapa={c.mapa} maximo={maximo} titulo={c.origem.id} />)}</div>
          </>
        ) : <p>Sem trajetos neste período.</p>}
      </section>
      <Tabela
        id="pe-title" titulo="Permanência por zona" colunas={colunas} nota="Zona é a faixa de até 1 m de cada lado da gôndola. Quem só passa também conta."
        linhas={colunas[0].permanencia.map(({ zona }): Linha => [`Zona ${zona}`, (a) => {
          const p = a.permanencia.find((x) => x.zona === zona)!;
          return p.media_s === null ? 'sem amostra' : `${p.media_s.toLocaleString('pt-BR')} s por visita (${p.visitas} visitas)`;
        }])}
      />
      <section className="panel" aria-labelledby="su-title">
        <h2 id="su-title">Sugestões de teste</h2>
        {sugestoes.length
          ? <ul>{sugestoes.map((s) => <li key={s.de + s.sku}><strong>{s.de}, {nomeProduto(s.sku)}</strong> ({s.amostra} visitas): {s.acao}</li>)}</ul>
          : <p>Nenhuma. São necessárias ao menos 20 visitas com retirada e conversão abaixo de 50%.</p>}
      </section>
    </div>
  );
}

/** Coorte de /v1/events, separada das execuções e nunca somada a elas. */
function Avulsas({ api }: { api: RetailApi }) {
  const [x, setX] = useState<{ dados: Indicadores | null; erro: string | null }>({ dados: null, erro: null });
  useEffect(() => {
    let vivo = true;
    api.indicadores().then(
      (dados) => vivo && setX({ dados, erro: null }),
      (e: unknown) => vivo && setX({ dados: null, erro: e instanceof Error ? e.message : String(e) }),
    );
    return () => void (vivo = false);
  }, [api]);
  return (
    <section className="panel" aria-labelledby="av-title">
      <h2 id="av-title">Visitas avulsas do simulador conectado</h2>
      <p className="hint">Outra coorte, gravada por /v1/events sem controle de estoque. Não entra nos números acima nem nos filtros.</p>
      {x.erro && <p role="alert">Não foi possível ler: {x.erro}.</p>}
      {x.dados && (
        <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="av-title">
          <table className="replay-table">
            <thead><tr><th scope="col">Produto</th><th scope="col">Retiradas</th><th scope="col">Devoluções</th><th scope="col">Conversão</th></tr></thead>
            <tbody>
              {x.dados.funil.map((l) => (
                <tr key={l.sku}>
                  <th scope="row">{nomeProduto(l.sku)}</th><td>{l.retiradas}</td><td>{l.devolucoes}</td>
                  <td>{taxa({ numerador: l.sessoes_com_compra_simulada, denominador: l.sessoes_com_retirada, valor: l.conversao })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
