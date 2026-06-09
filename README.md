# Mini EXT3/EXT4 Filesystem — Terminal

Projeto acadêmico — Sistemas Operacionais (T303)  
Prof. MSc. Felipe Jucá dos Santos

---

## Como rodar

```bash
python main.py           # EXT4 (padrão)
python main.py --ext3    # EXT3
python main.py --demo    # Popula com arquivos de exemplo
```

Não precisa instalar nada. Só Python 3.8+.

---

## Operações implementadas

| # | Operação | Descrição |
|---|----------|-----------|
| 1 | `ls` | Lista arquivos e diretórios |
| 2 | `criar` | Cria um novo arquivo |
| 3 | `ler` | Exibe o conteúdo de um arquivo |
| 4 | `escrever` | Sobrescreve o conteúdo |
| 5 | `acrescentar` | Acrescenta ao final |
| 6 | `apagar` | Remove um arquivo |
| 7 | `renomear` | Renomeia arquivo ou diretório |
| 8 | `mover` | Move para outro caminho |
| 9 | `copiar` | Copia um arquivo |
| 10 | `mkdir` | Cria diretório |
| 11 | `rmdir` | Remove diretório vazio |
| 12 | `cd` | Navega entre diretórios |
| 13 | `stat` | Exibe metadados do inode |
| 14 | `chmod` | Altera permissões |
| 15 | `symlink` | Cria link simbólico |
| 16 | `buscar` | Busca recursiva por nome |
| i | `inodes` | Tabela de inodes |
| j | `journal` | Entradas do journal JBD2 |
| s | `superbloco` | Metadados globais do volume |
| d | `df` | Uso do disco |

---

## Estrutura do projeto

```
mini_ext4/
├── main.py          # ponto de entrada
├── estruturas.py    # Superbloco, Inode, GrupoBlocos, Extent
├── journal.py       # Journal JBD2
├── filesystem.py    # todas as operações
├── menu.py          # interface de terminal
└── cores.py         # cores ANSI
```

---

## Estruturas EXT3/EXT4 simuladas

- **Superbloco** com magic number `0xEF53`, contadores e timestamps
- **Inodes** com permissões, hard links, timestamps e extents (EXT4)
- **Grupos de Blocos** com bitmap de blocos e inodes
- **Journal JBD2** com transações atômicas (begin → log → commit/abort)
- **Extents** (EXT4) vs blocos indiretos (EXT3)
- **Entradas de Diretório** mapeando nome → inode
