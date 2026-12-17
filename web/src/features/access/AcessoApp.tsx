import { useState } from 'react';
import { TopBar } from '../../components/TopBar';
import { ApiError, RetailApi } from '../../services/retailApi';
import { AREAS, vinculoAtivo, type Vinculo } from '../../services/sessao';
import { PainelAprovacoes } from './Aprovacoes';
import { useSessao } from './Portao';
import { PainelVinculos } from './Vinculos';

const apiPadrao = new RetailApi();
const ERROS: Record<string, string> = {
  expirado: 'O pedido de entrada expirou ou começou em outro navegador. Tente de novo.',
  cancelado: 'A entrada foi cancelada no provedor.',
  provedor: 'O provedor de login não respondeu como esperado. Nenhum acesso foi dado.',
  token: 'A identidade recebida não passou na conferência. Nenhum acesso foi dado.',
};
export const nomeVinculo = (v: Pick<Vinculo, 'papel' | 'area'>) => (v.area ? `${v.papel} de ${AREAS[v.area].toLowerCase()}` : v.papel);

export function AcessoApp({ api = apiPadrao }: { api?: RetailApi }) {
  const { sessao, reler } = useSessao();
  const [mensagem, setMensagem] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const erro = new URLSearchParams(location.search).get('erro');
  const ativo = vinculoAtivo(sessao);

  const enviar = async (rota: string, corpo: object) => {
    setOcupado(true);
    try {
      await api.pedirJson(rota, 'gestor', JSON.stringify(corpo));
      setMensagem('');
    } catch (e) {
      setMensagem(e instanceof ApiError ? `Não foi possível concluir: ${e.detalhe}.` : String(e));
    }
    await reler();
    setOcupado(false);
  };

  return (
    <div className="app">
      <TopBar storeId={ativo?.loja ?? '—'} clock="—" total={null} modo="acesso" />
      <main id="main" className="ops">
        {sessao.modo === 'piloto' && sessao.teste && (
          <p className="panel review" role="note"><span aria-hidden="true">⚠</span> Provedor de login falso, só para teste. As identidades não provam nada, e nenhuma aprovação libera a bancada.</p>
        )}
        <section className="panel" aria-labelledby="acesso-title">
          <h1 id="acesso-title">Acesso</h1>
          {sessao.modo === 'laboratorio' ? (
            <p>A API está no modo <code>laboratorio</code> ou não respondeu. Nele não há login: as chaves são públicas e os dados, sintéticos.</p>
          ) : !sessao.autenticado ? (
            <>
              {erro && <p role="alert"><span aria-hidden="true">⚠</span> {ERROS[erro] ?? 'Não foi possível entrar.'}</p>}
              <p>Entre com a conta da sua equipe. O RetailSense não recebe sua senha.</p>
              <a className="btn btn-primary" href="/v1/auth/login">Entrar</a>
            </>
          ) : (
            <>
              <dl className="kv">
                <dt>Pessoa</dt><dd>{sessao.pessoa.nome || 'sem nome'}</dd>
                <dt>Código</dt><dd><code>{sessao.pessoa.id}</code></dd>
                <dt>Sessão até</dt><dd>{new Date(sessao.expira_em * 1000).toLocaleTimeString('pt-BR')}. Usar a tela adia o prazo, até 8 horas no total</dd>
              </dl>
              {sessao.vinculos.length === 0 ? (
                <p role="status">Você ainda não tem acesso a nenhuma loja. Informe o código acima a quem administra.</p>
              ) : (
                <div className="playback-row" role="group" aria-label="Vínculo em uso">
                  {sessao.vinculos.map((v) => (
                    <button key={v.id} type="button" className="chip" aria-pressed={v.id === sessao.ativo} disabled={ocupado} onClick={() => void enviar('/v1/auth/vinculo', { vinculo: v.id })}>
                      {v.loja} • {nomeVinculo(v)}
                    </button>
                  ))}
                </div>
              )}
              {mensagem && <p role="alert">{mensagem}</p>}
              <div className="decisions">
                <button type="button" className="btn" disabled={ocupado} onClick={() => void enviar('/v1/auth/logout', {})}>Sair</button>
              </div>
              <p className="hint">Sair encerra a sessão aqui, mas não a sua conta no provedor.</p>
            </>
          )}
        </section>
        {sessao.modo === 'piloto' && sessao.autenticado && ativo?.papel === 'administrador' && <PainelVinculos key={ativo.id} api={api} eu={sessao.pessoa.id} />}
        {ativo && ['administrador', 'aprovador', 'gestor'].includes(ativo.papel) && <PainelAprovacoes key={`a-${ativo.id}`} api={api} vinculo={ativo} />}
      </main>
    </div>
  );
}
