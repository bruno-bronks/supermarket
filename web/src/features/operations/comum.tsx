import type { Comando } from './useApi';

export const hora = (iso: string) => new Date(iso).toLocaleTimeString('pt-BR');
export const rotaDe = (runId: string) => `/v1/runs/${encodeURIComponent(runId)}`;

/** Hora da última leitura e aviso de atraso, sempre com ícone e texto. */
export function Leitura({ lidaEm, erro }: { lidaEm: string | null; erro: string | null }) {
  if (erro)
    return (
      <p role="alert">
        <span className="badge badge-warn"><span aria-hidden="true">⚠</span> {lidaEm ? 'Dados atrasados' : 'Sem leitura'}</span>{' '}
        {erro}. {lidaEm && `Última leitura às ${hora(lidaEm)}. Ações bloqueadas até a API responder.`}
      </p>
    );
  return <p className="hint">{lidaEm ? `Última leitura da API às ${hora(lidaEm)}.` : 'Lendo a API…'}</p>;
}

export function Retorno({ comando }: { comando: Comando }) {
  return (
    <div className="ops-retorno">
      <p role="status">{comando.mensagem}</p>
      {comando.situacao === 'sem_retorno' && (
        <button type="button" className="btn btn-primary" onClick={() => void comando.reenviar()}>Reenviar o mesmo comando</button>
      )}
    </div>
  );
}
