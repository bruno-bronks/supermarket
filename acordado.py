"""Mantém o Windows acordado enquanto uma rodada longa roda (contrato 24, D119). Não muda a configuração de energia.

python acordado.py -- COMANDO [ARGUMENTOS]   roda o comando e devolve o código de saída dele
Em código: with acordado(): ...

O pedido vale só enquanto o comando roda e some quando ele termina, até se ele falhar.
Inclui a tela: nos computadores com espera moderna, a espera começa quando a tela apaga.
Quem fecha a tampa ou manda suspender continua mandando. Fora do Windows, nada acontece."""
import contextlib,os,shutil,subprocess,sys

ES_CONTINUOUS=0x80000000
ES_SYSTEM_REQUIRED=0x00000001
ES_DISPLAY_REQUIRED=0x00000002
ACORDADO=ES_CONTINUOUS|ES_SYSTEM_REQUIRED|ES_DISPLAY_REQUIRED

def _kernel():
    if sys.platform!='win32':
        return None
    import ctypes
    return ctypes.windll.kernel32

def _pedir(kernel,estado):
    return kernel is not None and bool(kernel.SetThreadExecutionState(estado))

@contextlib.contextmanager
def acordado(kernel=...):
    """Verdadeiro dentro do bloco se o Windows aceitou o pedido."""
    kernel=_kernel() if kernel is ... else kernel
    pedido=_pedir(kernel,ACORDADO)
    try:
        yield pedido
    finally:
        if pedido:
            _pedir(kernel,ES_CONTINUOUS)

def main(argv=None,kernel=...,rodar=subprocess.call):
    argv=sys.argv[1:] if argv is None else list(argv)
    if argv[:1]==['--']:
        argv=argv[1:]
    if not argv:
        print(__doc__,file=sys.stderr)
        return 2
    programa=localizar(argv[0])
    if programa is None:
        print(f'acordado: programa não encontrado: {argv[0]}',file=sys.stderr)
        return 127
    with acordado(kernel) as pedido:
        if not pedido:
            print('acordado: sem pedido ao Windows; o comando roda assim mesmo',file=sys.stderr)
        return rodar([programa,*argv[1:]])

def localizar(nome):
    """Caminho completo do programa, como o terminal o acharia: relativo à pasta atual ou no PATH, com ou sem .exe."""
    achado=shutil.which(nome)
    return os.path.abspath(achado) if achado else None

if __name__=='__main__':
    sys.exit(main())
