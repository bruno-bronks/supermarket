"""Gerar, prever e avaliar em arquivos separados. prever abre só observacoes.jsonl e, na regra nova, saidas.jsonl."""
import json
from pathlib import Path
from pydantic import ValidationError
from . import VERSAO,fisica,fusao
from .avaliador import julgar,resumir
from .modelos import Anotacao,Observacao,Previsao,Saida
from .previsor import prever
from .relatorio import uma_avaliacao
from .sensores import CENARIOS,anotar,observar,sair

SAIDA=Path(__file__).resolve().parents[1]/'saida'
# Faixas fixas e separadas (D18). Ajustes futuros da regra só podem olhar a primeira.
AJUSTE,AVALIACAO=range(1,1000),range(1001,2000)
REGRAS=('atual','nova')

def faixa(semente):
    return 'ajuste' if semente in AJUSTE else 'avaliação' if semente in AVALIACAO else 'fora das faixas'

def gravar(arquivo,linhas):
    arquivo.write_text(''.join(json.dumps(x.model_dump(),ensure_ascii=False)+'\n' for x in linhas),encoding='utf8',newline='\n')

def ler(arquivo,modelo):
    saida=[]
    for n,linha in enumerate(arquivo.read_text(encoding='utf8').splitlines(),1):
        if linha.strip():
            try:
                saida.append(modelo.model_validate_json(linha))
            except ValidationError as e:
                raise ValueError(f"{arquivo.name}, linha {n}: {e.errors()[0]['msg']}") from None
    return saida

def gravar_json(arquivo,dados):
    arquivo.write_text(json.dumps(dados,ensure_ascii=False,indent=1)+'\n',encoding='utf8',newline='\n')

def etapa_gerar(pasta,cenario,semente,visitas,sobrescrever=False):
    if not sobrescrever and any((pasta/n).exists() for n in ('observacoes.jsonl','saidas.jsonl','anotacao.jsonl')):
        raise ValueError(f'{pasta} já tem uma bancada. Escolha outra pasta')
    pasta.mkdir(parents=True,exist_ok=True)
    c=CENARIOS[cenario]
    verdade=fisica.gerar(semente,visitas,c['situacoes'])
    gravar(pasta/'observacoes.jsonl',observar(semente,verdade,c['falhas']))
    gravar(pasta/'saidas.jsonl',sair(semente,verdade,c['falhas']))
    gravar(pasta/'anotacao.jsonl',anotar(semente,verdade))
    gravar_json(pasta/'cenario.json',dict(versao=VERSAO,cenario=cenario,semente=semente,faixa=faixa(semente),visitas=visitas,**c))

def etapa_prever(pasta,regra='atual'):
    obs=ler(pasta/'observacoes.jsonl',Observacao)
    if regra=='nova':
        if not (pasta/'saidas.jsonl').exists():
            raise ValueError('A regra nova exige saidas.jsonl: sem a conferência na saída, corrigir a balança aumenta os erros')
        previsoes=fusao.prever(obs,ler(pasta/'saidas.jsonl',Saida))
    else:
        previsoes=prever(obs)
    gravar(pasta/'previsoes.jsonl',previsoes)
    gravar_json(pasta/'regra.json',dict(regra=regra,versao=fusao.VERSAO if regra=='nova' else None))

def etapa_avaliar(pasta):
    j=julgar([x.root for x in ler(pasta/'anotacao.jsonl',Anotacao)],ler(pasta/'previsoes.jsonl',Previsao))
    opcional=lambda n:json.loads((pasta/n).read_text(encoding='utf8')) if (pasta/n).exists() else None
    r=dict(cenario=opcional('cenario.json'),regra=opcional('regra.json'),**resumir([j]))  # a bancada real não tem cenario.json
    gravar_json(pasta/'relatorio.json',r)
    (pasta/'relatorio.md').write_text(uma_avaliacao(r),encoding='utf8',newline='\n')
    return j,r
