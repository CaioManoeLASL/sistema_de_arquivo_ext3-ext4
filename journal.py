"""
journal.py — Journal JBD2 (Journal Block Device 2)
===================================================
O EXT3 introduziu o journaling usando o JBD.
O EXT4 usa o JBD2, uma versão aprimorada.

Modos de journaling:
  • writeback → só metadados, mais rápido, menos seguro
  • ordered   → metadados journaled, dados escritos antes (PADRÃO EXT3/EXT4)
  • journal   → dados + metadados journaled, mais lento, mais seguro

Aqui simulamos o modo 'ordered':
  1. begin_transacao()  → abre uma transação
  2. registrar()        → loga cada operação
  3. commit()           → confirma — só aqui o dado é "persistido"
  4. abort()            → rollback em caso de erro
"""

import time
from dataclasses import dataclass, field


@dataclass
class EntradaJournal:
    sequencia: int
    operacao: str
    numero_inode: int   = 0
    confirmada: bool    = False
    timestamp: float    = field(default_factory=time.time)


class Journal:
    def __init__(self, max_entradas: int = 500):
        self.entradas:      list[EntradaJournal] = []
        self._pendentes:    list[EntradaJournal] = []
        self.sequencia:     int                  = 0
        self.max_entradas:  int                  = max_entradas
        self.em_transacao:  bool                 = False

    # ── Controle de transação ──────────────────────────────
    def begin(self, descricao: str = ""):
        self.em_transacao = True
        self._pendentes   = [self._nova(f"BEGIN: {descricao}")]

    def registrar(self, operacao: str, inode: int = 0):
        if not self.em_transacao:
            self.begin(operacao)
        self._pendentes.append(self._nova(operacao, inode))

    def commit(self):
        for e in self._pendentes:
            e.confirmada = True
        self._pendentes.append(self._nova("COMMIT ✓", confirmada=True))
        self.entradas.extend(self._pendentes)
        self._pendentes.clear()
        self.em_transacao = False
        # Checkpoint: mantém só as últimas N entradas
        if len(self.entradas) > self.max_entradas:
            self.entradas = self.entradas[-self.max_entradas:]

    def abort(self, motivo: str = ""):
        self._pendentes.append(self._nova(f"ABORT ✗ {motivo}"))
        self.entradas.extend(self._pendentes)
        self._pendentes.clear()
        self.em_transacao = False

    # ── Consulta ──────────────────────────────────────────
    def recentes(self, n: int = 15) -> list[EntradaJournal]:
        return self.entradas[-n:]

    def exibir(self, n: int = 15):
        from cores import C, subtitulo, linha
        subtitulo("JOURNAL JBD2 — Entradas Recentes")
        entradas = self.recentes(n)
        if not entradas:
            print(f"  {C.MUTED}(journal vazio){C.FIM}")
            return
        print(f"  {C.ROTULO}{'SEQ':>4}  {'STATUS':<8}  {'OPERAÇÃO':<40}  {'HORA'}{C.FIM}")
        linha()
        for e in reversed(entradas):
            status = f"{C.OK}COMMIT{C.FIM}" if "COMMIT" in e.operacao else \
                     f"{C.ERRO}ABORT{C.FIM}"  if "ABORT"  in e.operacao else \
                     f"{C.MUTED}LOG{C.FIM}"
            hora = time.strftime("%H:%M:%S", time.localtime(e.timestamp))
            op   = e.operacao[:40]
            print(f"  {e.sequencia:>4}  {status:<18}  {op:<40}  {C.MUTED}{hora}{C.FIM}")

        total   = len(self.entradas)
        commits = sum(1 for e in self.entradas if "COMMIT" in e.operacao)
        aborts  = sum(1 for e in self.entradas if "ABORT"  in e.operacao)
        linha()
        print(f"  Total: {total} entradas  |  Commits: {C.OK}{commits}{C.FIM}  |  Aborts: {C.ERRO}{aborts}{C.FIM}")

    # ── Privado ───────────────────────────────────────────
    def _nova(self, operacao: str, inode: int = 0, confirmada: bool = False):
        self.sequencia += 1
        return EntradaJournal(self.sequencia, operacao, inode, confirmada)
