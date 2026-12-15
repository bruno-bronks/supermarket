// Exportação dos agregados. Cada linha leva a origem completa, para não perder a coorte fora da tela.
import type { Analise, Taxa } from './contrato';

type Valor = string | number | null;
const CABECALHO = [
  'run_id', 'execucao', 'modo', 'semente', 'pausa', 'situacao', 'cursor', 'lida_em', 'de_ms', 'ate_ms', 'zona_filtro',
  'metrica', 'recorte', 'numerador', 'denominador', 'valor', 'unidade',
];

/** Separador ; e vírgula decimal, como o Excel em português espera. Texto nunca vira fórmula. */
function campo(v: Valor): string {
  if (v === null) return '';
  if (typeof v === 'number') return String(v).replace('.', ',');
  const seguro = /^[=+\-@\t\r]/.test(v) ? `'${v}` : v;
  return /[";\n\r]/.test(seguro) ? `"${seguro.replaceAll('"', '""')}"` : seguro;
}

export function gerarCsv(analises: readonly Analise[]): string {
  const linhas: Valor[][] = [CABECALHO];
  for (const a of analises) {
    const o = a.origem;
    const origem: Valor[] = [o.run_id, o.id, o.modo, o.semente, o.pausa, o.situacao, o.cursor, o.lida_em, o.periodo.de_ms, o.periodo.ate_ms, o.zona];
    const add = (metrica: string, recorte: string, valor: Valor, unidade: string, t?: Taxa) =>
      linhas.push([...origem, metrica, recorte, t?.numerador ?? null, t?.denominador ?? null, valor, unidade]);
    const taxa = (metrica: string, recorte: string, t: Taxa) => add(metrica, recorte, t.valor, 'fração', t);
    add('visitas_encerradas', '', o.visitas_encerradas, 'visitas');
    add('visitas_abertas', '', o.visitas_abertas, 'visitas');
    for (const f of a.funil) {
      add('retiradas', f.sku, f.retiradas, 'unidades');
      add('devolucoes', f.sku, f.devolucoes, 'unidades');
      taxa('conversao', f.sku, f.conversao);
      taxa('desistencia', f.sku, f.desistencia);
      taxa('fracao_devolvida', f.sku, f.fracao_devolvida);
    }
    taxa('divergencia', 'total', a.divergencia.total);
    for (const [m, n] of Object.entries(a.divergencia.por_motivo)) add('divergencia_motivo', m, n, 'leituras');
    for (const [m, n] of Object.entries(a.fila.por_motivo)) add('fila_aberta', m, n, 'pendências');
    for (const d of a.disponibilidade) {
      add('ruptura', d.sku, d.ruptura_ms, 'ms virtuais');
      add('abaixo_do_minimo', d.sku, d.abaixo_minimo_ms, 'ms virtuais');
      add('contagem_incerta', d.sku, d.incerta_ms, 'ms virtuais');
      add('tempo_observado', d.sku, d.observado_ms, 'ms virtuais');
    }
    for (const r of a.reposicao) {
      add('tarefas_concluidas', r.sku, r.tarefas, 'tarefas');
      add('unidades_repostas', r.sku, r.repostos, 'unidades');
      add('diferenca_de_contagem', r.sku, r.diferenca, 'unidades');
    }
    for (const p of a.permanencia) {
      add('permanencia', p.zona, p.pessoa_segundos, 'pessoa-segundos');
      add('permanencia_media', p.zona, p.media_s, 'segundos por visita');
    }
    for (const [c, l, v] of a.mapa.celulas) add('mapa', `x=${c * a.mapa.celula_m} z=${l * a.mapa.celula_m}`, v, a.mapa.unidade);
  }
  return '﻿' + linhas.map((l) => l.map(campo).join(';')).join('\r\n') + '\r\n';
}
