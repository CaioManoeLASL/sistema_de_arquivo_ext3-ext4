"""
cores.py — Cores ANSI para terminal
"""

class C:
    TITULO  = "\033[1;36m"    # ciano negrito  → títulos
    ROTULO  = "\033[0;33m"    # amarelo        → rótulos/chaves
    OK      = "\033[0;32m"    # verde          → sucesso
    ERRO    = "\033[0;31m"    # vermelho       → erros
    AVISO   = "\033[0;33m"    # amarelo        → avisos
    INFO    = "\033[0;34m"    # azul           → info
    MUTED   = "\033[0;90m"    # cinza          → texto secundário
    NEGRITO = "\033[1m"       # negrito
    FIM     = "\033[0m"       # reset

    DIR_COR  = "\033[1;34m"   # azul negrito   → diretórios
    ARQ_COR  = "\033[0;37m"   # branco         → arquivos
    LINK_COR = "\033[0;36m"   # ciano          → links simbólicos

def ok(msg):    print(f"  {C.OK}✓{C.FIM} {msg}")
def erro(msg):  print(f"  {C.ERRO}✗{C.FIM} {msg}")
def info(msg):  print(f"  {C.INFO}ℹ{C.FIM} {msg}")
def aviso(msg): print(f"  {C.AVISO}⚠{C.FIM} {msg}")

def linha(char="─", n=50):
    print(f"{C.MUTED}{char*n}{C.FIM}")

def titulo(texto, char="═"):
    tam = 50
    pad = max(0, (tam - len(texto) - 2) // 2)
    print(f"\n{C.TITULO}{char*tam}")
    print(f"{' '*pad} {texto}")
    print(f"{char*tam}{C.FIM}")

def subtitulo(texto):
    print(f"\n{C.TITULO}  {texto}")
    print(f"  {'─'*40}{C.FIM}")
