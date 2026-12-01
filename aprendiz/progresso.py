"""Progresso do jogador: faíscas, itens, upgrades, níveis da IA e o que fica salvo."""

import copy
import json
from dataclasses import asdict, dataclass, field
from typing import Literal

from .ia.cerebro import Memoria
from .ia.conceitos import CONCEITOS
from .ia.perfil import Perfil


@dataclass(frozen=True)
class Nivel:
    nome: str
    minimo: float
    frase: str


NIVEIS: tuple[Nivel, ...] = (
    Nivel("Recém-nascida", 0.0, "Não sabe nem o que é uma linha."),
    Nivel("Curiosa", 0.55, "Já percebe alguns padrões."),
    Nivel("Aprendiz", 0.75, "Fecha e bloqueia linhas com frequência."),
    Nivel("Estrategista", 0.88, "Pensa em garfos e defesas."),
    Nivel("Mestre", 0.94, "Quase não erra mais."),
)
"""Níveis pela precisão da IA (ver `precisao` em ia/cerebro.py)."""


def nivel_de(precisao: float) -> int:
    return max(i for i, n in enumerate(NIVEIS) if precisao >= n.minimo)


Grupo = Literal["poder", "visao", "tema", "efeito"]


@dataclass(frozen=True)
class Item:
    id: str
    nome: str
    preco: int
    grupo: Grupo
    descricao: str


CONSUMIVEIS: tuple[Item, ...] = (
    Item(
        "dica", "Dica", 2, "poder", "Mostra um lance perfeito, calculado por minimax. A IA não vê."
    ),
    Item("desfazer", "Desfazer", 2, "poder", "Volta o seu último lance e a resposta dela."),
    Item("amnesia", "Amnésia", 5, "poder", "A IA esquece tudo o que aprendeu na última partida."),
)

PERMANENTES: tuple[Item, ...] = (
    Item("espelho", "Espelho", 6, "visao", "Mostra onde a IA acha que você vai jogar."),
    Item(
        "lente",
        "Lente",
        4,
        "visao",
        "Mostra os números por trás do mapa de calor: chance e valor de cada lance.",
    ),
    Item("brasa", "Tema Brasa", 5, "tema", "Fogo e carvão."),
    Item("oceano", "Tema Oceano", 5, "tema", "Azul profundo."),
    Item("papel", "Tema Papel", 5, "tema", "Claro, de caderno."),
    Item("cometa", "Cometa", 6, "efeito", "Cada peça sua chega com um rastro de luz."),
    Item("supernova", "Supernova", 8, "efeito", "Vitórias explodem bem maior."),
)

TEMAS = ("noite", "brasa", "oceano", "papel")

ITENS = {i.id: i for i in CONSUMIVEIS + PERMANENTES}

Resultado = Literal["vitoria", "empate", "derrota"]


@dataclass
class Rodada:
    resultado: Resultado
    precisao: float
    nivel: int


@dataclass
class Progresso:
    faiscas: int = 3
    itens: dict[str, int] = field(default_factory=lambda: {i.id: 0 for i in CONSUMIVEIS})
    permanentes: list[str] = field(default_factory=list)
    tema: str = "noite"
    rodadas: list[Rodada] = field(default_factory=list)

    def tem(self, id: str) -> bool:
        return id in self.permanentes


def recompensa(r: Resultado, nivel_da_ia: int) -> int:
    """Faíscas por rodada. Vencer uma IA mais forte paga mais."""
    if r == "vitoria":
        return 2 + nivel_da_ia
    if r == "empate":
        return 2 if nivel_da_ia >= 2 else 1
    return 0


def comprar(p: Progresso, id: str) -> bool:
    """Compra um item se houver faíscas. Upgrade permanente só se compra uma vez."""
    item = ITENS.get(id)
    if item is None or p.faiscas < item.preco:
        return False
    if item.grupo == "poder":
        p.itens[id] = p.itens.get(id, 0) + 1
    elif id in p.permanentes:
        return False
    else:
        p.permanentes.append(id)
        if item.grupo == "tema":
            p.tema = id  # Tema novo já entra em uso.
    p.faiscas -= item.preco
    return True


VERSAO = 1


@dataclass
class Salvo:
    memoria: Memoria = field(default_factory=Memoria)
    memoria_anterior: Memoria | None = None
    """A memória antes da última partida, para a Amnésia."""
    perfil: Perfil = field(default_factory=Perfil)
    progresso: Progresso = field(default_factory=Progresso)

    def guardar_memoria(self) -> None:
        self.memoria_anterior = copy.deepcopy(self.memoria)

    def para_json(self) -> str:
        return json.dumps({"versao": VERSAO, **asdict(self)}, separators=(",", ":"))


def _memoria(d: dict) -> Memoria:
    m = Memoria(**d)
    # Um conceito novo numa versão futura começa em zero em vez de quebrar o jogo salvo.
    m.w = {c: float(m.w.get(c, 0.0)) for c in CONCEITOS}
    return m


def de_json(texto: str | None) -> Salvo:
    """Lê o jogo salvo. Se não houver, ou estiver corrompido, começa do zero."""
    if not texto:
        return Salvo()
    try:
        d = json.loads(texto)
        if d.get("versao") != VERSAO:
            return Salvo()
        progresso = d["progresso"]
        anterior = d.get("memoria_anterior")
        return Salvo(
            memoria=_memoria(d["memoria"]),
            memoria_anterior=_memoria(anterior) if anterior else None,
            perfil=Perfil(**d["perfil"]),
            progresso=Progresso(
                faiscas=progresso["faiscas"],
                itens={**Progresso().itens, **progresso["itens"]},
                permanentes=[x for x in progresso["permanentes"] if x in ITENS],
                tema=progresso.get("tema", "noite") if progresso.get("tema") in TEMAS else "noite",
                rodadas=[Rodada(**r) for r in progresso["rodadas"]],
            ),
        )
    except (ValueError, KeyError, TypeError):
        return Salvo()
