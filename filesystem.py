"""
filesystem.py — Motor do Mini EXT3/EXT4
========================================
Implementa todas as operações sobre o sistema de arquivos:
  criar, ler, escrever, sobrescrever, apagar, renomear,
  mover, copiar, mkdir, rmdir, ls, stat, chmod, symlink, find
"""

import math
import time
from typing import Optional

from estruturas import (
    Superbloco, Inode, EntradaDiretorio, GrupoBlocos, Extent,
    TIPO_REGULAR, TIPO_DIRETORIO, TIPO_SYMLINK,
    TAMANHO_BLOCO, BLOCOS_POR_GRUPO, INODES_POR_GRUPO, INODE_RAIZ,
    _fmt_tamanho, _fmt_tempo,
)
from journal import Journal

#  Exceções
class ErrFS(Exception):          pass
class ArquivoNaoEncontrado(ErrFS): pass
class ArquivoJaExiste(ErrFS):    pass
class NaoEDiretorio(ErrFS):      pass
class NaoEArquivo(ErrFS):        pass
class SemEspaco(ErrFS):          pass
class NomeInvalido(ErrFS):       pass
class PermissaoNegada(ErrFS):    pass

#  Sistema de Arquivos
class SistemaArquivosEXT4:
    """
    Mini EXT3/EXT4 em memória.

    Estrutura interna:
      superbloco           → Superbloco
      grupos[]             → lista de GrupoBlocos
      inodes{}             → {numero_inode: Inode}
      dados{}              → {numero_inode: bytes}   (conteúdo dos arquivos)
      diretorios{}         → {numero_inode: [EntradaDiretorio]}
      pool_blocos[]        → blocos livres disponíveis
      journal              → Journal JBD2
    """

    def __init__(self, total_blocos: int = 256,
                 nome_volume: str = "mini_ext4",
                 tipo_fs: str = "ext4"):
        self.tipo_fs = tipo_fs
        n_grupos     = max(1, total_blocos // BLOCOS_POR_GRUPO)
        total_inodes = n_grupos * INODES_POR_GRUPO

        self.superbloco = Superbloco(
            tipo_fs           = tipo_fs,
            nome_volume       = nome_volume,
            total_blocos      = total_blocos,
            blocos_livres     = total_blocos - 8,
            blocos_reservados = max(1, total_blocos // 20),
            total_inodes      = total_inodes,
            inodes_livres     = total_inodes - 2,
            tem_extents       = (tipo_fs == "ext4"),
            tem_64bit         = (tipo_fs == "ext4"),
        )

        self.grupos: list[GrupoBlocos] = [
            GrupoBlocos(numero_grupo=g, primeiro_bloco=g * BLOCOS_POR_GRUPO)
            for g in range(n_grupos)
        ]

        self.pool_blocos: list[int] = list(range(8, total_blocos))
        self.inodes:      dict[int, Inode]              = {}
        self.dados:       dict[int, bytes]              = {}
        self.diretorios:  dict[int, list[EntradaDiretorio]] = {}
        self._prox_inode: int = INODE_RAIZ
        self.journal      = Journal()

        self._init_raiz()
        self._init_lost_found()
        self._montar()

    # ── Inicialização ──────────────────────────────────────────────────────────

    def _montar(self):
        self.superbloco.contagem_montagens += 1
        self.superbloco.ultima_montagem     = time.time()

    def _init_raiz(self):
        raiz = Inode(numero=INODE_RAIZ, tipo=TIPO_DIRETORIO,
                     permissoes=0o755, hard_links=2)
        self.inodes[INODE_RAIZ]     = raiz
        self.diretorios[INODE_RAIZ] = [
            EntradaDiretorio(INODE_RAIZ, ".",  TIPO_DIRETORIO),
            EntradaDiretorio(INODE_RAIZ, "..", TIPO_DIRETORIO),
        ]

    def _init_lost_found(self):
        self.mkdir("/lost+found")

    # ── Alocação ───────────────────────────────────────────────────────────────

    def _alocar_inode(self, tipo: str) -> Inode:
        if self.superbloco.inodes_livres <= 0:
            raise SemEspaco("Sem inodes livres")
        self._prox_inode += 1
        num = self._prox_inode

        g = (num - INODE_RAIZ) // INODES_POR_GRUPO
        if g < len(self.grupos):
            bg = self.grupos[g]
            local = (num - INODE_RAIZ) % INODES_POR_GRUPO
            if local < len(bg.bitmap_inodes):
                bg.bitmap_inodes[local] = True
                bg.inodes_livres = max(0, bg.inodes_livres - 1)

        self.superbloco.inodes_livres -= 1
        inode = Inode(numero=num, tipo=tipo,
                      usa_extents=(self.tipo_fs == "ext4"))
        self.inodes[num] = inode
        return inode

    def _alocar_blocos(self, n_bytes: int) -> list[int]:
        n = max(1, math.ceil(n_bytes / TAMANHO_BLOCO))
        if len(self.pool_blocos) < n:
            raise SemEspaco(f"Sem blocos suficientes (precisam {n})")
        blocos = [self.pool_blocos.pop(0) for _ in range(n)]
        self.superbloco.blocos_livres -= n
        for b in blocos:
            g = b // BLOCOS_POR_GRUPO
            if g < len(self.grupos):
                local = b % BLOCOS_POR_GRUPO
                bg = self.grupos[g]
                if local < len(bg.bitmap_blocos):
                    bg.bitmap_blocos[local] = True
                    bg.blocos_livres = max(0, bg.blocos_livres - 1)
        return blocos

    def _liberar_blocos(self, blocos: list[int]):
        for b in blocos:
            self.pool_blocos.append(b)
            self.superbloco.blocos_livres += 1
            g = b // BLOCOS_POR_GRUPO
            if g < len(self.grupos):
                local = b % BLOCOS_POR_GRUPO
                bg = self.grupos[g]
                if local < len(bg.bitmap_blocos):
                    bg.bitmap_blocos[local] = False
                    bg.blocos_livres += 1

    # ── Resolução de caminho ───────────────────────────────────────────────────

    def _resolver(self, caminho: str) -> tuple[int, int, str]:
        """
        Retorna (inode_pai, inode_alvo_ou_-1, nome_final)
        """
        partes = [p for p in caminho.strip("/").split("/") if p]
        if not partes:
            return INODE_RAIZ, INODE_RAIZ, ""

        cur = INODE_RAIZ
        for i, parte in enumerate(partes):
            entradas = self.diretorios.get(cur, [])
            encontrado = next((e for e in entradas if e.nome == parte), None)
            if encontrado is None:
                if i == len(partes) - 1:
                    return cur, -1, parte
                raise ArquivoNaoEncontrado(f"Caminho não encontrado: /{'/'.join(partes[:i+1])}")
            if i < len(partes) - 1:
                ino = self.inodes.get(encontrado.numero_inode)
                if not ino or not ino.eh_diretorio():
                    raise NaoEDiretorio(f"'{parte}' não é um diretório")
            cur = encontrado.numero_inode

        partes_pai = partes[:-1]
        pai = INODE_RAIZ
        for p in partes_pai:
            ents = self.diretorios.get(pai, [])
            f    = next((e for e in ents if e.nome == p), None)
            pai  = f.numero_inode
        return pai, cur, partes[-1]

    def _validar_nome(self, nome: str):
        if not nome or len(nome) > 255:
            raise NomeInvalido("Nome vazio ou maior que 255 caracteres")
        if "/" in nome or nome in (".", ".."):
            raise NomeInvalido(f"Nome inválido: '{nome}'")

    #  OPERAÇÕES PRINCIPAIS

    def criar(self, caminho: str, conteudo: str = "",
              permissoes: int = 0o644) -> Inode:
        """Cria um arquivo regular."""
        pai_ino, existente, nome = self._resolver(caminho)
        self._validar_nome(nome)
        if existente != -1:
            raise ArquivoJaExiste(f"Já existe: {caminho}")

        self.journal.begin(f"criar {caminho}")
        try:
            dados = conteudo.encode("utf-8")
            blocos = self._alocar_blocos(len(dados)) if dados else []

            inode = self._alocar_inode(TIPO_REGULAR)
            inode.permissoes      = permissoes
            inode.tamanho         = len(dados)
            inode.contagem_blocos = max(1, math.ceil(len(dados) / 512))
            inode.blocos_dados    = blocos
            self.dados[inode.numero] = dados

            entrada = EntradaDiretorio(inode.numero, nome, TIPO_REGULAR)
            self.diretorios[pai_ino].append(entrada)
            self.inodes[pai_ino].atualizar_mtime()

            self.journal.registrar(f"arquivo criado: {caminho}", inode.numero)
            self.journal.commit()
            self.superbloco.ultima_escrita = time.time()
            return inode
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def ler(self, caminho: str) -> str:
        """Lê o conteúdo de um arquivo."""
        _, ino, _ = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(f"Arquivo não encontrado: {caminho}")
        inode = self.inodes.get(ino)
        if not inode:
            raise ArquivoNaoEncontrado(caminho)
        if inode.eh_diretorio():
            raise NaoEArquivo(f"'{caminho}' é um diretório")
        inode.acessado_em = time.time()
        self.journal.registrar(f"leitura: {caminho}", ino)
        self.journal.commit()
        return self.dados.get(ino, b"").decode("utf-8", errors="replace")

    def escrever(self, caminho: str, conteudo: str) -> Inode:
        """Sobrescreve o conteúdo de um arquivo (cria se não existir)."""
        _, ino, _ = self._resolver(caminho)
        if ino == -1:
            return self.criar(caminho, conteudo)

        inode = self.inodes.get(ino)
        if not inode:
            raise ArquivoNaoEncontrado(caminho)
        if inode.eh_diretorio():
            raise NaoEArquivo(f"'{caminho}' é um diretório")

        self.journal.begin(f"escrever {caminho}")
        try:
            self._liberar_blocos(inode.blocos_dados)
            dados = conteudo.encode("utf-8")
            blocos = self._alocar_blocos(len(dados)) if dados else []
            inode.blocos_dados    = blocos
            inode.tamanho         = len(dados)
            inode.contagem_blocos = max(1, math.ceil(len(dados) / 512))
            inode.atualizar_mtime()
            self.dados[ino] = dados

            self.journal.registrar(f"escrita: {caminho}", ino)
            self.journal.commit()
            self.superbloco.ultima_escrita = time.time()
            return inode
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def acrescentar(self, caminho: str, conteudo: str) -> Inode:
        """Acrescenta conteúdo ao final de um arquivo."""
        atual = self.ler(caminho)
        return self.escrever(caminho, atual + conteudo)

    def apagar(self, caminho: str):
        """Remove um arquivo."""
        pai_ino, ino, nome = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(f"Arquivo não encontrado: {caminho}")
        inode = self.inodes.get(ino)
        if not inode:
            raise ArquivoNaoEncontrado(caminho)
        if inode.eh_diretorio():
            raise NaoEArquivo(f"Use rmdir para remover diretórios: {caminho}")

        self.journal.begin(f"apagar {caminho}")
        try:
            self.diretorios[pai_ino] = [
                e for e in self.diretorios[pai_ino] if e.nome != nome
            ]
            inode.deletado_em = time.time()
            inode.hard_links -= 1
            if inode.hard_links <= 0:
                self._liberar_blocos(inode.blocos_dados)
                self.dados.pop(ino, None)
                del self.inodes[ino]
                self.superbloco.inodes_livres += 1
            self.inodes[pai_ino].atualizar_mtime()
            self.journal.registrar(f"arquivo apagado: {caminho}", ino)
            self.journal.commit()
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def renomear(self, caminho: str, novo_nome: str) -> Inode:
        """Renomeia um arquivo ou diretório."""
        pai_ino, ino, nome_antigo = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(f"Não encontrado: {caminho}")
        self._validar_nome(novo_nome)
        if any(e.nome == novo_nome for e in self.diretorios[pai_ino]):
            raise ArquivoJaExiste(f"Já existe '{novo_nome}' neste diretório")

        self.journal.begin(f"renomear {caminho} → {novo_nome}")
        try:
            for e in self.diretorios[pai_ino]:
                if e.nome == nome_antigo:
                    e.nome = novo_nome
                    break
            inode = self.inodes[ino]
            inode.atualizar_mtime()
            self.inodes[pai_ino].atualizar_mtime()
            self.journal.registrar(f"renomeado: {caminho} → {novo_nome}", ino)
            self.journal.commit()
            return inode
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def mover(self, origem: str, destino: str) -> Inode:
        """Move arquivo/diretório para outro caminho."""
        pai_src, ino_src, nome_src = self._resolver(origem)
        if ino_src == -1:
            raise ArquivoNaoEncontrado(f"Origem não encontrada: {origem}")

        pai_dst, ino_dst, nome_dst = self._resolver(destino)

        # Se o destino é um diretório existente, move para dentro dele
        if ino_dst != -1 and self.inodes.get(ino_dst) and self.inodes[ino_dst].eh_diretorio():
            pai_dst  = ino_dst
            nome_dst = nome_src
            if any(e.nome == nome_dst for e in self.diretorios.get(pai_dst, [])):
                raise ArquivoJaExiste(f"Já existe '{nome_dst}' no destino")
        elif ino_dst != -1:
            raise ArquivoJaExiste(f"Destino já existe: {destino}")

        self.journal.begin(f"mover {origem} → {destino}")
        try:
            inode_src = self.inodes[ino_src]
            self.diretorios[pai_src] = [
                e for e in self.diretorios[pai_src] if e.nome != nome_src
            ]
            nova_entrada = EntradaDiretorio(ino_src, nome_dst, inode_src.tipo)
            self.diretorios.setdefault(pai_dst, []).append(nova_entrada)
            inode_src.atualizar_mtime()
            self.inodes[pai_src].atualizar_mtime()
            self.inodes[pai_dst].atualizar_mtime()
            self.journal.registrar(f"movido: {origem} → {destino}", ino_src)
            self.journal.commit()
            return inode_src
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def copiar(self, origem: str, destino: str) -> Inode:
        """Copia um arquivo."""
        conteudo = self.ler(origem)
        _, ino_src, _ = self._resolver(origem)
        perm = self.inodes[ino_src].permissoes
        return self.criar(destino, conteudo, perm)

    def mkdir(self, caminho: str, permissoes: int = 0o755) -> Inode:
        """Cria um diretório."""
        pai_ino, existente, nome = self._resolver(caminho)
        self._validar_nome(nome)
        if existente != -1:
            raise ArquivoJaExiste(f"Já existe: {caminho}")

        self.journal.begin(f"mkdir {caminho}")
        try:
            inode = self._alocar_inode(TIPO_DIRETORIO)
            inode.permissoes = permissoes
            inode.hard_links = 2
            inode.tamanho    = TAMANHO_BLOCO

            self.diretorios[inode.numero] = [
                EntradaDiretorio(inode.numero, ".",  TIPO_DIRETORIO),
                EntradaDiretorio(pai_ino,      "..", TIPO_DIRETORIO),
            ]
            self.diretorios[pai_ino].append(
                EntradaDiretorio(inode.numero, nome, TIPO_DIRETORIO)
            )
            self.inodes[pai_ino].hard_links += 1
            self.inodes[pai_ino].atualizar_mtime()
            self.journal.registrar(f"diretório criado: {caminho}", inode.numero)
            self.journal.commit()
            return inode
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def rmdir(self, caminho: str):
        """Remove um diretório vazio."""
        pai_ino, ino, nome = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(f"Diretório não encontrado: {caminho}")
        if ino == INODE_RAIZ:
            raise PermissaoNegada("Não é possível remover o diretório raiz")
        inode = self.inodes.get(ino)
        if not inode or not inode.eh_diretorio():
            raise NaoEDiretorio(f"Não é um diretório: {caminho}")
        reais = [e for e in self.diretorios.get(ino, []) if e.nome not in (".", "..")]
        if reais:
            raise ErrFS(f"Diretório não está vazio: {caminho}")

        self.journal.begin(f"rmdir {caminho}")
        try:
            self.diretorios[pai_ino] = [
                e for e in self.diretorios[pai_ino] if e.nome != nome
            ]
            del self.diretorios[ino]
            del self.inodes[ino]
            self.superbloco.inodes_livres += 1
            self.inodes[pai_ino].hard_links -= 1
            self.inodes[pai_ino].atualizar_mtime()
            self.journal.registrar(f"diretório removido: {caminho}", ino)
            self.journal.commit()
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def listar(self, caminho: str = "/") -> list[dict]:
        """Lista o conteúdo de um diretório."""
        _, ino, _ = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(f"Diretório não encontrado: {caminho}")
        inode = self.inodes.get(ino)
        if not inode or not inode.eh_diretorio():
            raise NaoEDiretorio(f"Não é um diretório: {caminho}")
        inode.acessado_em = time.time()

        resultado = []
        for entrada in self.diretorios.get(ino, []):
            if entrada.nome in (".", ".."):
                continue
            filho = self.inodes.get(entrada.numero_inode)
            if not filho:
                continue
            resultado.append({
                "nome":        entrada.nome,
                "tipo":        filho.tipo,
                "inode":       filho.numero,
                "permissoes":  filho.permissoes_str(),
                "tamanho":     filho.tamanho,
                "modificado":  _fmt_tempo(filho.modificado_em),
            })
        return sorted(resultado, key=lambda x: (x["tipo"] != TIPO_DIRETORIO, x["nome"]))

    def stat(self, caminho: str) -> Inode:
        """Retorna o inode de um arquivo/diretório."""
        _, ino, _ = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(f"Não encontrado: {caminho}")
        return self.inodes[ino]

    def chmod(self, caminho: str, permissoes: int) -> Inode:
        """Altera permissões."""
        _, ino, _ = self._resolver(caminho)
        if ino == -1:
            raise ArquivoNaoEncontrado(caminho)
        inode = self.inodes[ino]
        inode.permissoes = permissoes
        inode.atualizar_mtime()
        self.journal.registrar(f"chmod {oct(permissoes)}: {caminho}", ino)
        self.journal.commit()
        return inode

    def symlink(self, alvo: str, caminho_link: str) -> Inode:
        """Cria um link simbólico."""
        pai_ino, existente, nome = self._resolver(caminho_link)
        self._validar_nome(nome)
        if existente != -1:
            raise ArquivoJaExiste(f"Já existe: {caminho_link}")

        self.journal.begin(f"symlink {caminho_link} → {alvo}")
        try:
            inode = self._alocar_inode(TIPO_SYMLINK)
            inode.permissoes = 0o777
            inode.tamanho    = len(alvo.encode())
            self.dados[inode.numero] = alvo.encode("utf-8")
            self.diretorios[pai_ino].append(
                EntradaDiretorio(inode.numero, nome, TIPO_SYMLINK)
            )
            self.inodes[pai_ino].atualizar_mtime()
            self.journal.registrar(f"symlink: {caminho_link} → {alvo}", inode.numero)
            self.journal.commit()
            return inode
        except Exception as e:
            self.journal.abort(str(e))
            raise

    def buscar(self, nome: str, inicio: str = "/") -> list[str]:
        """Busca recursiva por nome."""
        resultados: list[str] = []
        self._buscar_recursivo(nome, inicio, resultados)
        return resultados

    def _buscar_recursivo(self, nome: str, caminho: str, resultados: list):
        _, ino, _ = self._resolver(caminho)
        if ino == -1:
            return
        inode = self.inodes.get(ino)
        if not inode or not inode.eh_diretorio():
            return
        for entrada in self.diretorios.get(ino, []):
            if entrada.nome in (".", ".."):
                continue
            completo = caminho.rstrip("/") + "/" + entrada.nome
            if nome.lower() in entrada.nome.lower():
                resultados.append(completo)
            filho = self.inodes.get(entrada.numero_inode)
            if filho and filho.eh_diretorio():
                self._buscar_recursivo(nome, completo, resultados)

    def df(self) -> dict:
        """Estatísticas de uso do disco."""
        sb = self.superbloco
        usados = sb.total_blocos - sb.blocos_livres
        pct    = (usados / sb.total_blocos * 100) if sb.total_blocos else 0
        return {
            "volume":        sb.nome_volume,
            "tipo":          sb.tipo_fs.upper(),
            "total_blocos":  sb.total_blocos,
            "usados":        usados,
            "livres":        sb.blocos_livres,
            "pct":           round(pct, 1),
            "total_inodes":  sb.total_inodes,
            "inodes_usados": sb.total_inodes - sb.inodes_livres,
            "inodes_livres": sb.inodes_livres,
            "total_bytes":   sb.total_blocos * sb.tamanho_bloco,
            "usados_bytes":  usados * sb.tamanho_bloco,
            "livres_bytes":  sb.blocos_livres * sb.tamanho_bloco,
        }
