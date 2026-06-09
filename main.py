#!/usr/bin/env python3
"""
main.py — Ponto de entrada do Mini EXT3/EXT4 Filesystem
=========================================================

Projeto: Sistemas Operacionais (T303)
Prof.: MSc. Felipe Jucá dos Santos
Tema:  EXT3 / EXT4

Estrutura do projeto:
  main.py         → ponto de entrada
  estruturas.py   → Superbloco, Inode, EntradaDiretorio, GrupoBlocos, Extent
  journal.py      → Journal JBD2 (transações, commit, abort)
  filesystem.py   → Engine com todas as operações do FS
  menu.py         → Interface interativa de terminal
  cores.py        → Helpers de cor ANSI

Como rodar:
  python main.py              # EXT4 (padrão)
  python main.py --ext3       # EXT3
  python main.py --demo       # Popula com arquivos de demonstração
"""

import sys
from filesystem import SistemaArquivosEXT4
from menu import menu_principal
from cores import C, titulo, ok, info, linha


def seed_demo(fs: SistemaArquivosEXT4):
    """Cria estrutura de demonstração no filesystem."""
    try:
        fs.mkdir("/home")
        fs.mkdir("/home/aluno")
        fs.mkdir("/etc")
        fs.mkdir("/var")
        fs.mkdir("/var/log")
        fs.mkdir("/tmp")

        fs.criar("/home/aluno/readme.txt",
            "Mini EXT4 - Sistema de Arquivos\n"
            "================================\n\n"
            "Operações disponíveis:\n"
            "  - Criar, ler, escrever, apagar arquivos\n"
            "  - Criar e remover diretórios\n"
            "  - Renomear, mover, copiar\n"
            "  - Links simbólicos\n"
            "  - Journal JBD2\n"
            "  - Permissões (chmod)\n"
        )

        fs.criar("/home/aluno/notas.txt",
            "Anotações sobre EXT3/EXT4\n\n"
            "EXT3:\n"
            "  - Journaling com JBD\n"
            "  - Blocos indiretos (simples, duplos, triplos)\n"
            "  - Max arquivo: ~2 TB\n\n"
            "EXT4:\n"
            "  - Journaling com JBD2\n"
            "  - Extents (intervalos contíguos)\n"
            "  - Max arquivo: ~16 TB\n"
            "  - Endereçamento 64-bit\n"
        )

        fs.criar("/etc/hostname", "mini-ext4-system\n")

        fs.criar("/etc/fstab",
            "# <dispositivo>  <ponto>  <tipo>  <opções>  <dump>  <pass>\n"
            "/dev/sda1        /        ext4    defaults  0       1\n"
            "/dev/sda2        /home    ext4    defaults  0       2\n"
            "tmpfs            /tmp     tmpfs   defaults  0       0\n"
        )

        fs.criar("/var/log/sistema.log",
            "[BOOT] Sistema iniciado\n"
            "[INFO] EXT4 montado em /\n"
            "[INFO] Journal JBD2 ativado\n"
            "[INFO] Extents habilitados\n"
        )

        fs.symlink("/home/aluno", "/home/user")
        fs.criar("/tmp/temp.tmp", "arquivo temporário\n", 0o600)

    except Exception as e:
        pass  # ignora se já existir


def tela_boot(tipo_fs: str):
    import time
    msgs = [
        f"Inicializando {tipo_fs.upper()} filesystem...",
        "Verificando superbloco...",
        "Lendo grupos de blocos...",
        "Montando journal JBD2...",
        "Filesystem montado com sucesso.",
    ]
    print(f"\n{C.MUTED}", end="")
    for msg in msgs:
        print(f"  [ OK ] {msg}")
        time.sleep(0.12)
    print(C.FIM)


def main():
    tipo_fs = "ext4"
    demo    = False

    for arg in sys.argv[1:]:
        if arg == "--ext3":
            tipo_fs = "ext3"
        elif arg == "--demo":
            demo = True
        elif arg in ("-h", "--help"):
            print(__doc__)
            sys.exit(0)

    tela_boot(tipo_fs)

    fs  = SistemaArquivosEXT4(total_blocos=256, nome_volume="mini_ext4", tipo_fs=tipo_fs)
    cwd = ["root"]

    if demo:
        seed_demo(fs)
        info("Arquivos de demonstração criados.")

    menu_principal(fs, cwd)


if __name__ == "__main__":
    main()
