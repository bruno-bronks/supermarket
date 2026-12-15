// Evidência e decisão humana, usadas no acompanhamento (S3) e na fila de Operações (S4).
import { useId, useState } from 'react';
import { nomeProduto } from '../../replay/format';
import type { Decisao, Pendencia } from './acompanhamento';
import type { Motivo } from './contrato';

export const MOTIVO: Record<Motivo, string> = {
  divergencia: 'Câmera e balança discordam',
  sinal_unico: 'Só um sensor registrou',
  confianca: 'Confiança abaixo de 0,95',
  sem_saldo: 'Retirada com prateleira sem saldo',
};
/** Lista fechada: nenhum texto livre entra no registro (D13). */
export const JUSTIFICATIVAS = {
  evidencia_conferida: 'Evidência conferida',
  contagem_fisica: 'Contagem física',
  leitura_invalida: 'Leitura inválida',
  outro: 'Outro',
} as const;
export type Justificativa = keyof typeof JUSTIFICATIVAS;

const sensor = (v: string | null) => v ?? 'sem leitura';

export function Evidencia({ p }: { p: Pendencia }) {
  return (
    <dl className="kv">
      <dt>Cliente</dt><dd><code>{p.sessao}</code></dd>
      <dt>Produto</dt><dd>{nomeProduto(p.sku)}</dd>
      <dt>Câmera</dt><dd>{sensor(p.camera)}</dd>
      <dt>Balança</dt><dd>{sensor(p.balanca)}</dd>
      <dt>Confiança</dt><dd>{p.confianca?.toLocaleString('pt-BR', { minimumFractionDigits: 2 }) ?? '—'}</dd>
      <dt>Na prateleira</dt><dd>{p.saldo}{p.conferida && ' • contada depois da leitura'}</dd>
      <dt>No carrinho</dt><dd>{p.noCarrinho}</dd>
    </dl>
  );
}

export function BotoesDecisao({ p, bloqueado, onDecidir }: {
  p: Pendencia;
  bloqueado: boolean;
  onDecidir(d: Decisao, j: Justificativa): void;
}) {
  const [j, setJ] = useState<Justificativa | ''>('');
  const id = useId();
  const semSaldo = p.saldo === 0 && !p.conferida;
  const decidir = (d: Decisao) => j && onDecidir(d, j);
  const parado = bloqueado || !j;
  return (
    <>
      <label className="field" htmlFor={id}>
        Justificativa
        <select id={id} value={j} onChange={(e) => setJ(e.currentTarget.value as Justificativa | '')}>
          <option value="">Escolha antes de decidir</option>
          {Object.entries(JUSTIFICATIVAS).map(([k, texto]) => <option key={k} value={k}>{texto}</option>)}
        </select>
      </label>
      <div className="decisions" role="group" aria-label={`Decisão do revisor para ${p.sessao}`}>
        <button type="button" className="btn" disabled={parado || semSaldo} onClick={() => decidir('pegar')}>Confirmar retirada</button>
        <button type="button" className="btn" disabled={parado || p.noCarrinho === 0} onClick={() => decidir('devolver')}>Confirmar devolução</button>
        <button type="button" className="btn" disabled={parado} onClick={() => decidir('ignorar')}>Ignorar leitura</button>
      </div>
      {semSaldo && <p className="hint">Sem saldo, a retirada só pode ser confirmada depois de contar a prateleira em Operações.</p>}
    </>
  );
}
