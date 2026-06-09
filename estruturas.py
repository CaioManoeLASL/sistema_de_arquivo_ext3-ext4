"""
estruturas.py — Estruturas de dados do Mini EXT3/EXT4
======================================================
Simula as principais estruturas internas do EXT3/EXT4:
  • Superbloco   → metadados globais do volume
  • Inode        → metadados de cada arquivo/diretório
  • Entrada de diretório → mapeamento nome → inode
  • Grupo de Blocos → bitmap de blocos e inodes
"""

import time
from dataclasses import dataclass, field
from typing import Optional

#  Constantes
TAMANHO_BLOCO    = 4096
TAMANHO_INODE    = 256
INODES_POR_GRUPO = 32
BLOCOS_POR_GRUPO = 64
INODE_RAIZ       = 2
MAGIC_EXT        = 0xEF53


#  Tipo de arquivo
TIPO_REGULAR   = "regular"
TIPO_DIRETORIO = "diretório"
TIPO_SYMLINK   = "symlink"


#  Superbloco
@dataclass
class Superbloco:
    """
    Superbloco do EXT3/EXT4.
    Fica no bloco 1 de cada grupo (offset 1024 bytes no grupo 0).
    Contém todas as informações globais do volume.
    """
    tipo_fs: str           = "ext4"
    nome_volume: str       = "mini_ext4"
    magic: int             = MAGIC_EXT

    total_blocos: int      = 0
    blocos_livres: int     = 0
    total_inodes: int      = 0
    inodes_livres: int     = 0
    blocos_reservados: int = 0

    tamanho_bloco: int     = TAMANHO_BLOCO
    tamanho_inode: int     = TAMANHO_INODE
    blocos_por_grupo: int  = BLOCOS_POR_GRUPO
    inodes_por_grupo: int  = INODES_POR_GRUPO

    criado_em: float       = field(default_factory=time.time)
    ultima_montagem: float = field(default_factory=time.time)
    ultima_escrita: float  = field(default_factory=time.time)

    contagem_montagens: int     = 0
    max_montagens: int          = 30
    estado: str                 = "limpo"

    # Features EXT3/EXT4
    tem_journal: bool      = True
    tem_extents: bool      = True
    tem_64bit: bool        = True
    inode_journal: int     = 8

    def exibir(self):
        from cores import C
        print(f"\n{C.TITULO}{'─'*50}")
        print(f"  SUPERBLOCO — {self.nome_volume.upper()}")
        print(f"{'─'*50}{C.FIM}")
        dados = [
            ("Tipo",              self.tipo_fs.upper()),
            ("Magic Number",      hex(self.magic)),
            ("Total de Blocos",   self.total_blocos),
            ("Blocos Livres",     self.blocos_livres),
            ("Total de Inodes",   self.total_inodes),
            ("Inodes Livres",     self.inodes_livres),
            ("Tamanho do Bloco",  f"{self.tamanho_bloco} bytes"),
            ("Tamanho do Inode",  f"{self.tamanho_inode} bytes"),
            ("Journaling",        "✓ Ativo" if self.tem_journal else "✗ Inativo"),
            ("Extents (EXT4)",    "✓ Ativo" if self.tem_extents else "✗ Inativo"),
            ("Endereç. 64-bit",   "✓ Ativo" if self.tem_64bit else "✗ Inativo"),
            ("Estado",            self.estado),
            ("Montagens",         f"{self.contagem_montagens}/{self.max_montagens}"),
            ("Criado em",         _fmt_tempo(self.criado_em)),
        ]
        for chave, valor in dados:
            print(f"  {C.ROTULO}{chave:<20}{C.FIM} {valor}")


#  Inode
@dataclass
class Inode:
    """
    Inode do EXT3/EXT4.
    Armazena todos os metadados de um arquivo ou diretório.
    No EXT4, os blocos de dados são referenciados via Extents.
    No EXT3, via blocos diretos/indiretos (simulado aqui).
    """
    numero: int
    tipo: str                   = TIPO_REGULAR
    permissoes: int             = 0o644       # rw-r--r--
    uid: int                    = 1000
    gid: int                    = 1000
    tamanho: int                = 0
    hard_links: int             = 1
    contagem_blocos: int        = 0

    criado_em: float            = field(default_factory=time.time)
    modificado_em: float        = field(default_factory=time.time)
    acessado_em: float          = field(default_factory=time.time)
    deletado_em: Optional[float] = None

    blocos_dados: list          = field(default_factory=list)
    usa_extents: bool           = True   # EXT4: extents

    def eh_diretorio(self):
        return self.tipo == TIPO_DIRETORIO

    def atualizar_mtime(self):
        self.modificado_em = time.time()
        self.acessado_em   = time.time()

    def permissoes_str(self):
        p = self.permissoes
        prefixo = "d" if self.eh_diretorio() else ("l" if self.tipo == TIPO_SYMLINK else "-")
        bits = []
        for shift in (6, 3, 0):
            bits.append("r" if (p >> shift) & 4 else "-")
            bits.append("w" if (p >> shift) & 2 else "-")
            bits.append("x" if (p >> shift) & 1 else "-")
        return prefixo + "".join(bits)

    def exibir(self):
        from cores import C
        print(f"\n{C.TITULO}  Inode #{self.numero}{C.FIM}")
        dados = [
            ("Tipo",         self.tipo),
            ("Permissões",   self.permissoes_str()),
            ("UID/GID",      f"{self.uid}/{self.gid}"),
            ("Tamanho",      _fmt_tamanho(self.tamanho)),
            ("Hard Links",   self.hard_links),
            ("Blocos",       self.contagem_blocos),
            ("Extents",      "✓ (EXT4)" if self.usa_extents else "✗ (EXT3 indireto)"),
            ("Criado",       _fmt_tempo(self.criado_em)),
            ("Modificado",   _fmt_tempo(self.modificado_em)),
        ]
        for chave, valor in dados:
            print(f"    {C.ROTULO}{chave:<14}{C.FIM} {valor}")


#  Entrada de Diretório
@dataclass
class EntradaDiretorio:
    """
    Entrada em um diretório EXT3/EXT4.
    Mapeia um nome de arquivo → número do inode.
    """
    numero_inode: int
    nome: str
    tipo: str = TIPO_REGULAR


#  Grupo de Blocos
@dataclass
class GrupoBlocos:
    """
    Grupo de blocos do EXT3/EXT4.
    Cada grupo tem seu próprio bitmap de blocos e de inodes.
    """
    numero_grupo: int
    primeiro_bloco: int
    bitmap_blocos: list = field(default_factory=list)   # True = usado
    bitmap_inodes: list = field(default_factory=list)   # True = usado
    blocos_livres: int  = BLOCOS_POR_GRUPO
    inodes_livres: int  = INODES_POR_GRUPO

    def __post_init__(self):
        if not self.bitmap_blocos:
            self.bitmap_blocos = [False] * BLOCOS_POR_GRUPO
        if not self.bitmap_inodes:
            self.bitmap_inodes = [False] * INODES_POR_GRUPO


#  Extent (EXT4)
@dataclass
class Extent:
    """
    Extent do EXT4.
    Mapeia um intervalo contíguo de blocos lógicos → físicos.
    Substitui os blocos indiretos do EXT3 (muito mais eficiente).
    """
    bloco_logico: int     # primeiro bloco lógico do arquivo
    bloco_fisico: int     # primeiro bloco físico no disco
    comprimento: int      # quantidade de blocos contíguos


#  Helpers
def _fmt_tamanho(n: int) -> str:
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n} {unidade}" if unidade == "B" else f"{n:.1f} {unidade}"
        n /= 1024
    return f"{n:.1f} TB"

def _fmt_tempo(ts: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
