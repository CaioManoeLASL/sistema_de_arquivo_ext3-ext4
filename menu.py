"""
menu.py — Interface de terminal do Mini EXT3/EXT4
==================================================
Menu interativo com todas as operações do sistema de arquivos.
"""

import os
import sys
from estruturas import TIPO_DIRETORIO, TIPO_SYMLINK, _fmt_tamanho, _fmt_tempo
from filesystem import (
    SistemaArquivosEXT4,
    ErrFS, ArquivoNaoEncontrado, ArquivoJaExiste,
    NaoEDiretorio, NaoEArquivo, SemEspaco, NomeInvalido, PermissaoNegada,
)
from cores import C, ok, erro, info, aviso, linha, titulo, subtitulo

#  Helpers de entrada

def _input(prompt: str) -> str:
    return input(f"  {C.ROTULO}{prompt}{C.FIM} ").strip()

def _confirmar(prompt: str) -> bool:
    r = input(f"  {C.AVISO}{prompt} [s/N]{C.FIM} ").strip().lower()
    return r == "s"

def _pausar():
    input(f"\n  {C.MUTED}Pressione Enter para continuar...{C.FIM}")

def _limpar():
    os.system("cls" if os.name == "nt" else "clear")


#  Exibição de listagem (ls)

def _exibir_ls(fs: SistemaArquivosEXT4, caminho: str):
    try:
        itens = fs.listar(caminho)
    except Exception as e:
        erro(str(e))
        return

    print(f"\n  {C.MUTED}Conteúdo de {C.NEGRITO}{caminho}{C.FIM}")
    linha()
    print(f"  {C.ROTULO}{'PERM':<12} {'INODE':>6}  {'TAMANHO':>8}  {'MODIFICADO':<20}  NOME{C.FIM}")
    linha()

    if not itens:
        print(f"  {C.MUTED}(diretório vazio){C.FIM}")
    else:
        for item in itens:
            if item["tipo"] == TIPO_DIRETORIO:
                cor_nome = C.DIR_COR
                icone    = "📁"
                tam_str  = "<DIR>"
            elif item["tipo"] == TIPO_SYMLINK:
                cor_nome = C.LINK_COR
                icone    = "🔗"
                tam_str  = _fmt_tamanho(item["tamanho"])
            else:
                cor_nome = C.ARQ_COR
                icone    = "📄"
                tam_str  = _fmt_tamanho(item["tamanho"])

            print(
                f"  {C.MUTED}{item['permissoes']:<12}{C.FIM}"
                f" {C.MUTED}{item['inode']:>6}{C.FIM}"
                f"  {tam_str:>8}"
                f"  {C.MUTED}{item['modificado']:<20}{C.FIM}"
                f"  {icone} {cor_nome}{item['nome']}{C.FIM}"
            )

    linha()
    print(f"  {len(itens)} item(ns)")


#  Exibição de uso de disco (df)

def _exibir_df(fs: SistemaArquivosEXT4):
    d = fs.df()
    subtitulo("USO DO DISCO")

    # Barra de progresso
    pct   = d["pct"]
    barras = int(pct / 2)
    barra  = f"{'█' * barras}{'░' * (50 - barras)}"
    cor    = C.OK if pct < 70 else (C.AVISO if pct < 90 else C.ERRO)

    print(f"\n  Volume  : {C.NEGRITO}{d['volume']}{C.FIM}  ({d['tipo']})")
    print(f"  [{cor}{barra}{C.FIM}] {pct}%")
    print()
    print(f"  {'Total':<12}: {_fmt_tamanho(d['total_bytes'])}  ({d['total_blocos']} blocos)")
    print(f"  {'Usado':<12}: {_fmt_tamanho(d['usados_bytes'])}  ({d['usados']} blocos)")
    print(f"  {'Livre':<12}: {_fmt_tamanho(d['livres_bytes'])}  ({d['livres']} blocos)")
    print()
    print(f"  {'Inodes Total':<12}: {d['total_inodes']}")
    print(f"  {'Inodes Usados':<12}: {d['inodes_usados']}")
    print(f"  {'Inodes Livres':<12}: {d['inodes_livres']}")

#  Menus

def menu_principal(fs: SistemaArquivosEXT4, cwd: list[str]) -> tuple[SistemaArquivosEXT4, list[str]]:
    while True:
        _limpar()
        caminho_atual = "/" + "/".join(cwd[1:]) if len(cwd) > 1 else "/"

        titulo(f"Mini {fs.tipo_fs.upper()} Filesystem")
        print(f"  {C.ROTULO}Diretório atual:{C.FIM} {C.DIR_COR}{caminho_atual}{C.FIM}\n")

        opcoes = [
            ("1",  "ls",          "Listar arquivos"),
            ("2",  "criar",       "Criar arquivo"),
            ("3",  "ler",         "Ler arquivo"),
            ("4",  "escrever",    "Escrever / Sobrescrever"),
            ("5",  "acrescentar", "Acrescentar ao arquivo"),
            ("6",  "apagar",      "Apagar arquivo"),
            ("7",  "renomear",    "Renomear"),
            ("8",  "mover",       "Mover"),
            ("9",  "copiar",      "Copiar"),
            ("10", "mkdir",       "Criar diretório"),
            ("11", "rmdir",       "Remover diretório"),
            ("12", "cd",          "Navegar (cd)"),
            ("13", "stat",        "Info do arquivo (stat)"),
            ("14", "symlink",     "Link simbólico"),
            ("15", "buscar",      "Buscar arquivo"),
            ("",   "",            ""),
            ("i",  "inodes",      "Ver tabela de inodes"),
            ("j",  "journal",     "Ver journal JBD2"),
            ("s",  "superbloco",  "Ver superbloco"),
            ("d",  "df",          "Uso do disco"),
            ("",   "",            ""),
            ("0",  "sair",        "Sair"),
        ]

        for num, cmd, desc in opcoes:
            if not num:
                print()
                continue
            print(f"  {C.ROTULO}[{num:>2}]{C.FIM}  {C.MUTED}{cmd:<14}{C.FIM}  {desc}")

        print()
        escolha = _input("Escolha:").lower()

        # ── Operações ───────────────────────────────────────────

        if escolha == "0":
            _limpar()
            titulo("Até logo!")
            print(f"  {C.MUTED}Volume desmontado com sucesso.{C.FIM}\n")
            sys.exit(0)

        elif escolha == "1":
            _limpar()
            _exibir_ls(fs, caminho_atual)
            _pausar()

        elif escolha == "2":
            _limpar()
            subtitulo("CRIAR ARQUIVO")
            nome     = _input("Nome do arquivo (ex: notas.txt):")
            if not nome:
                aviso("Nome vazio, operação cancelada.")
                _pausar(); continue
            caminho  = caminho_atual.rstrip("/") + "/" + nome
            print(f"  {C.MUTED}Digite o conteúdo (linha vazia para terminar):{C.FIM}")
            linhas = []
            while True:
                l = input("  > ")
                if l == "":
                    break
                linhas.append(l)
            conteudo = "\n".join(linhas)
            try:
                ino = fs.criar(caminho, conteudo)
                ok(f"Arquivo criado: {caminho}  (inode #{ino.numero})")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "3":
            _limpar()
            subtitulo("LER ARQUIVO")
            nome    = _input("Caminho do arquivo:")
            caminho = _resolver_caminho(nome, caminho_atual)
            try:
                conteudo = fs.ler(caminho)
                print(f"\n  {C.TITULO}── Conteúdo de {caminho} ──{C.FIM}")
                linha()
                for l in conteudo.split("\n"):
                    print(f"  {l}")
                linha()
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "4":
            _limpar()
            subtitulo("ESCREVER / SOBRESCREVER")
            nome    = _input("Caminho do arquivo:")
            caminho = _resolver_caminho(nome, caminho_atual)
            print(f"  {C.AVISO}Atenção: o conteúdo atual será substituído.{C.FIM}")
            print(f"  {C.MUTED}Digite o novo conteúdo (linha vazia para terminar):{C.FIM}")
            linhas = []
            while True:
                l = input("  > ")
                if l == "":
                    break
                linhas.append(l)
            conteudo = "\n".join(linhas)
            try:
                ino = fs.escrever(caminho, conteudo)
                ok(f"Arquivo salvo: {caminho}  ({ino.tamanho} bytes)")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "5":
            _limpar()
            subtitulo("ACRESCENTAR AO ARQUIVO")
            nome    = _input("Caminho do arquivo:")
            caminho = _resolver_caminho(nome, caminho_atual)
            print(f"  {C.MUTED}Conteúdo a acrescentar (linha vazia para terminar):{C.FIM}")
            linhas = []
            while True:
                l = input("  > ")
                if l == "":
                    break
                linhas.append(l)
            conteudo = "\n" + "\n".join(linhas)
            try:
                ino = fs.acrescentar(caminho, conteudo)
                ok(f"Conteúdo acrescentado. Novo tamanho: {ino.tamanho} bytes")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "6":
            _limpar()
            subtitulo("APAGAR ARQUIVO")
            nome    = _input("Caminho do arquivo:")
            caminho = _resolver_caminho(nome, caminho_atual)
            if _confirmar(f"Confirma apagar '{caminho}'?"):
                try:
                    fs.apagar(caminho)
                    ok(f"Arquivo apagado: {caminho}")
                except ErrFS as e:
                    erro(str(e))
            else:
                aviso("Operação cancelada.")
            _pausar()

        elif escolha == "7":
            _limpar()
            subtitulo("RENOMEAR")
            nome      = _input("Caminho atual:")
            caminho   = _resolver_caminho(nome, caminho_atual)
            novo_nome = _input("Novo nome:")
            try:
                fs.renomear(caminho, novo_nome)
                ok(f"Renomeado para: {novo_nome}")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "8":
            _limpar()
            subtitulo("MOVER")
            origem  = _resolver_caminho(_input("Origem:"),  caminho_atual)
            destino = _resolver_caminho(_input("Destino:"), caminho_atual)
            try:
                fs.mover(origem, destino)
                ok(f"Movido: {origem} → {destino}")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "9":
            _limpar()
            subtitulo("COPIAR")
            origem  = _resolver_caminho(_input("Origem:"),  caminho_atual)
            destino = _resolver_caminho(_input("Destino:"), caminho_atual)
            try:
                ino = fs.copiar(origem, destino)
                ok(f"Copiado para: {destino}  (inode #{ino.numero})")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "10":
            _limpar()
            subtitulo("CRIAR DIRETÓRIO")
            nome    = _input("Nome do diretório:")
            caminho = _resolver_caminho(nome, caminho_atual)
            try:
                ino = fs.mkdir(caminho)
                ok(f"Diretório criado: {caminho}  (inode #{ino.numero})")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "11":
            _limpar()
            subtitulo("REMOVER DIRETÓRIO")
            nome    = _input("Caminho do diretório (deve estar vazio):")
            caminho = _resolver_caminho(nome, caminho_atual)
            if _confirmar(f"Confirma remover '{caminho}'?"):
                try:
                    fs.rmdir(caminho)
                    ok(f"Diretório removido: {caminho}")
                    # Se estava no diretório removido, sobe
                    if caminho_atual.startswith(caminho):
                        cwd = ["root"]
                except ErrFS as e:
                    erro(str(e))
            else:
                aviso("Operação cancelada.")
            _pausar()

        elif escolha == "12":
            _limpar()
            subtitulo("NAVEGAR (cd)")
            destino = _input("Diretório (ex: /home  ou  ..  ou  subpasta):")
            if destino == "..":
                if len(cwd) > 1:
                    cwd = cwd[:-1]
                    ok(f"Agora em: /{'/'.join(cwd[1:])}")
                else:
                    aviso("Já está na raiz.")
            elif destino == "/":
                cwd = ["root"]
                ok("Agora em: /")
            else:
                alvo = _resolver_caminho(destino, caminho_atual)
                try:
                    ino = fs.stat(alvo)
                    if not ino.eh_diretorio():
                        erro(f"'{alvo}' não é um diretório.")
                    else:
                        partes = [p for p in alvo.strip("/").split("/") if p]
                        cwd = ["root"] + partes
                        ok(f"Agora em: {alvo}")
                except ErrFS as e:
                    erro(str(e))
            _pausar()

        elif escolha == "13":
            _limpar()
            subtitulo("STAT — INFO DO ARQUIVO")
            nome    = _input("Caminho:")
            caminho = _resolver_caminho(nome, caminho_atual)
            try:
                ino = fs.stat(caminho)
                ino.exibir()
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "16":
            _limpar()
            subtitulo("CHMOD — ALTERAR PERMISSÕES")
            nome    = _input("Caminho:")
            caminho = _resolver_caminho(nome, caminho_atual)
            perm_s  = _input("Permissões em octal (ex: 644  755  600):")
            try:
                perm = int(perm_s, 8)
                ino  = fs.chmod(caminho, perm)
                ok(f"Permissões alteradas para {oct(perm)} ({ino.permissoes_str()})")
            except ValueError:
                erro("Valor octal inválido.")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "14":
            _limpar()
            subtitulo("SYMLINK — LINK SIMBÓLICO")
            alvo = _input("Alvo (arquivo/diretório destino):")
            link = _resolver_caminho(_input("Caminho do link:"), caminho_atual)
            try:
                ino = fs.symlink(alvo, link)
                ok(f"Link criado: {link} → {alvo}  (inode #{ino.numero})")
            except ErrFS as e:
                erro(str(e))
            _pausar()

        elif escolha == "15":
            _limpar()
            subtitulo("BUSCAR ARQUIVO")
            nome = _input("Nome (ou parte do nome):")
            inicio = _input("Buscar a partir de (Enter para raiz):")
            inicio = inicio if inicio else "/"
            resultados = fs.buscar(nome, inicio)
            if resultados:
                ok(f"{len(resultados)} resultado(s):")
                for r in resultados:
                    print(f"    {C.DIR_COR if 'dir' in r else C.ARQ_COR}{r}{C.FIM}")
            else:
                aviso("Nenhum arquivo encontrado.")
            _pausar()

        elif escolha == "i":
            _limpar()
            _exibir_inodes(fs)
            _pausar()

        elif escolha == "j":
            _limpar()
            fs.journal.exibir(20)
            _pausar()

        elif escolha == "s":
            _limpar()
            fs.superbloco.exibir()
            _pausar()

        elif escolha == "d":
            _limpar()
            _exibir_df(fs)
            _pausar()

        else:
            aviso("Opção inválida.")
            _pausar()

    return fs, cwd


#  Tabela de Inodes

def _exibir_inodes(fs: SistemaArquivosEXT4):
    subtitulo("TABELA DE INODES")
    print(f"  {C.ROTULO}{'#':>5}  {'TIPO':<12}  {'PERM':<11}  {'TAMANHO':>8}  {'LINKS':>5}  {'EXTENTS':<8}  MODIFICADO{C.FIM}")
    linha()
    for num, ino in sorted(fs.inodes.items()):
        tipo_str = "diretório" if ino.eh_diretorio() else ino.tipo
        ext_str  = "✓ EXT4" if ino.usa_extents else "✗ EXT3"
        tam_str  = _fmt_tamanho(ino.tamanho) if not ino.eh_diretorio() else "<DIR>"
        print(
            f"  {num:>5}  {tipo_str:<12}  {ino.permissoes_str():<11}"
            f"  {tam_str:>8}  {ino.hard_links:>5}  {ext_str:<8}"
            f"  {C.MUTED}{_fmt_tempo(ino.modificado_em)}{C.FIM}"
        )
    linha()
    print(f"  Total: {len(fs.inodes)} inodes alocados")


#  Helper de caminho

def _resolver_caminho(entrada: str, cwd: str) -> str:
    """Resolve caminho relativo ou absoluto."""
    entrada = entrada.strip()
    if not entrada:
        return cwd
    if entrada.startswith("/"):
        return entrada
    return cwd.rstrip("/") + "/" + entrada
