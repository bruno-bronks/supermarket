"""Registro de aprovações humanas (S7A, D39 e D40). O sistema registra e confere; nunca aprova, renova ou sugere.

Cada decisão vale para uma versão exata do documento e da regra de fusão. Nada é editado nem apagado."""
import argparse,hashlib,sys
from collections import Counter
from contextlib import closing
from datetime import date
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field,ValidationError,field_validator
import acesso
from acesso import AREAS,LOJAS,RAIZ,Area,ConfiguracaoInvalida,fora_do_projeto,identity,piloto,so_piloto,teste
from banco import Indisponivel
from domain import Name
from simulator.bancada.campanha import Campanha

ESCOPOS=('bancada','loja')
Escopo=Literal['bancada','loja']
REGRA=('shadow.py',*(f'simulator/bancada/{n}.py' for n in ('previsor','fusao','campanha','captura')))
PREENCHER='[PREENCHER'   # marca dos rascunhos em docs/bancada/
LIMITE_DOCUMENTO=200_000
Resumo=Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]

class Decisao(BaseModel):
    model_config=ConfigDict(strict=True,extra='forbid')
    id:Name
    escopo:Escopo
    area:Area
    decisao:Literal['aprovar','recusar']
    justificativa:str=Field(min_length=10,max_length=1000,pattern=r'\S')
    validade_dias:int=Field(ge=1,le=90)
    documento:Resumo=Field(description='Hash do documento que a pessoa leu')
    regra:Resumo

    @field_validator('justificativa')
    @classmethod
    def sem_nulo(cls,v):
        if '\0' in v:
            raise ValueError('caractere nulo não é aceito')   # o PostgreSQL não o guarda
        return v

def conectar(loja):
    con=acesso.conectar(loja)
    if con.postgres:
        return con
    con.execute('''CREATE TABLE IF NOT EXISTS aprovacoes(n INTEGER PRIMARY KEY, loja TEXT, id TEXT, escopo TEXT, area TEXT, decisao TEXT,
        pessoa TEXT, em INTEGER, vence INTEGER, documento TEXT, regra TEXT, justificativa TEXT, corpo TEXT, teste INTEGER, UNIQUE(loja,id))''')
    for acao in ('UPDATE','DELETE'):
        con.execute(f'''CREATE TRIGGER IF NOT EXISTS aprovacoes_sem_{acao.lower()} BEFORE {acao} ON aprovacoes
            BEGIN SELECT RAISE(ABORT,'Aprovação não pode ser alterada'); END''')
    return con

def ler_campanha():
    """(texto, motivo de bloqueio). A campanha diz os pesos, as zonas e os equipamentos do ensaio."""
    try:
        texto=(fora_do_projeto('RETAIL_DOCUMENTOS')/'campanha.json').read_bytes().replace(b'\r\n',b'\n').decode('utf8')
        c=Campanha.model_validate_json(texto)
    except OSError:
        return None,'campanha ausente'
    except (UnicodeDecodeError,ValidationError):
        return None,'campanha inválida'
    return texto,'campanha simulada' if c.simulada else 'campanha vencida' if c.valida_ate<date.fromtimestamp(acesso.agora()) else None

def resumo_regra():
    """Hash do código da regra e da captura e da campanha: mudar qualquer um exige nova aprovação."""
    h=hashlib.sha256()
    for nome in REGRA:
        # O Git pode trocar o fim de linha; a regra continua a mesma.
        h.update(nome.encode()+b'\0'+(RAIZ/nome).read_bytes().replace(b'\r\n',b'\n')+b'\0')
    h.update(b'campanha.json\0'+(ler_campanha()[0] or '').encode())
    return h.hexdigest()

def ler_documento(escopo,area):
    """(texto, hash) ou None. Um documento por escopo e área, fora da pasta do projeto."""
    p=fora_do_projeto('RETAIL_DOCUMENTOS')/f'{escopo}-{area}.md'
    try:
        b=p.read_bytes()
        if len(b)>LIMITE_DOCUMENTO or not b.strip():
            return None
        return b.decode('utf8'),hashlib.sha256(b).hexdigest()
    except (OSError,UnicodeDecodeError):
        return None

def situacao(con,loja,escopo):
    regra,t=resumo_regra(),acesso.agora()
    areas,motivos={},[]
    for area in AREAS:
        doc=ler_documento(escopo,area)
        x=con.execute('''SELECT a.*,p.nome FROM aprovacoes a LEFT JOIN pessoas p ON p.id=a.pessoa
            WHERE a.loja=? AND a.escopo=? AND a.area=? ORDER BY a.n DESC LIMIT 1''',(loja,escopo,area)).fetchone()
        s=('documento ausente' if not doc else 'documento incompleto' if PREENCHER in doc[0] else 'sem decisão' if not x else 'recusada' if x['decisao']=='recusar' else
           'documento alterado' if x['documento']!=doc[1] else 'regra alterada' if x['regra']!=regra else
           'vencida' if x['vence']<=t else 'provedor de teste' if x['teste'] or teste() else 'válida')
        areas[area]=dict(situacao=s,documento=doc and doc[1],
                         decisao=x and {k:x[k] for k in ('decisao','pessoa','nome','em','vence','justificativa')})
        if s!='válida':
            motivos.append(f'{area}: {s}')
    if falta:=ler_campanha()[1]:
        motivos.append(falta)
    if escopo=='loja':
        motivos.append('S7C ainda não tem contrato aprovado')
    quem=Counter(a['decisao']['pessoa'] for a in areas.values() if a['decisao'] and a['decisao']['decisao']=='aprovar')
    return dict(escopo=escopo,liberado=not motivos,motivos=motivos,regra=regra,areas=areas,mesma_pessoa=any(n>1 for n in quem.values()))

def rotas_aprovacoes():
    api=APIRouter(prefix='/v1/approvals')

    def leitor(user=Depends(identity)):
        so_piloto()
        if user[1] not in ('administrador','aprovador','gestor'):
            raise HTTPException(403)
        return user

    @api.get('')
    def consultar(user=Depends(leitor)):
        with closing(conectar(user[0])) as con:
            con.fotografar()
            return dict(loja=user[0],escopos=[situacao(con,user[0],e) for e in ESCOPOS],historico=[dict(x) for x in con.execute(
                '''SELECT a.id,a.escopo,a.area,a.decisao,a.pessoa,p.nome,a.em,a.vence,a.justificativa,a.documento,a.regra
                   FROM aprovacoes a LEFT JOIN pessoas p ON p.id=a.pessoa WHERE a.loja=? ORDER BY a.n DESC LIMIT 100''',(user[0],))])

    @api.get('/documents/{escopo}/{area}')
    def documento(escopo:Escopo,area:Area,user=Depends(leitor)):
        doc=ler_documento(escopo,area)
        if not doc:
            raise HTTPException(404,'Documento ausente')
        return dict(escopo=escopo,area=area,texto=doc[0],documento=doc[1],regra=resumo_regra(),campanha=ler_campanha()[0])

    @api.post('')
    def decidir(d:Decisao,user=Depends(leitor)):
        if user[1]!='aprovador' or user.area!=d.area:
            raise HTTPException(403,'Só quem tem esta área no vínculo pode decidir')
        with closing(conectar(user[0])) as con,con:
            con.gravar((user[0],'aprovacoes'))
            x=con.execute('SELECT corpo,pessoa FROM aprovacoes WHERE loja=? AND id=?',(user[0],d.id)).fetchone()
            if x and (x['corpo']!=d.model_dump_json() or x['pessoa']!=user.pessoa):
                raise HTTPException(409,'ID reutilizado com conteúdo diferente')
            if not x:
                if d.escopo=='loja':
                    raise HTTPException(409,'S7C ainda não tem contrato aprovado')
                doc=ler_documento(d.escopo,d.area)
                if not doc or doc[1]!=d.documento or resumo_regra()!=d.regra:
                    raise HTTPException(409,'O documento ou a regra mudou. Leia a versão atual antes de decidir')
                if d.decisao=='aprovar' and PREENCHER in doc[0]:
                    raise HTTPException(409,'O documento ainda tem partes a preencher')
                t=acesso.agora()
                con.execute('''INSERT INTO aprovacoes(loja,id,escopo,area,decisao,pessoa,em,vence,documento,regra,justificativa,corpo,teste)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',(user[0],d.id,d.escopo,d.area,d.decisao,user.pessoa,t,t+86400*d.validade_dias,
                    d.documento,d.regra,d.justificativa,d.model_dump_json(),teste()))
            return dict(duplicado=bool(x),situacao=situacao(con,user[0],d.escopo))

    return api

def main(argv=None):
    a=argparse.ArgumentParser(prog='aprovacoes',description='Confere se um escopo está liberado. Só lê; não existe comando para aprovar.')
    a.add_argument('loja',choices=LOJAS)
    a.add_argument('escopo',choices=ESCOPOS)
    a=a.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf8') if hasattr(sys.stdout,'reconfigure') else None
    try:
        if not piloto():
            raise ConfiguracaoInvalida('Defina RETAIL_MODO=piloto')
        with closing(conectar(a.loja)) as con:
            s=situacao(con,a.loja,a.escopo)
    except ConfiguracaoInvalida as e:
        sys.exit(str(e))
    except Indisponivel:
        sys.exit('Banco indisponível')
    if not s['liberado']:
        sys.exit('Bloqueado. '+'; '.join(s['motivos']))
    print('Liberado')

if __name__=='__main__':
    main()
