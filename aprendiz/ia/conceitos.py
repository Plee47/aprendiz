"""Conceitos são o que a IA consegue perceber num lance.

Ela não sabe de antemão quais são bons: cada um começa com peso 0 e o peso é aprendido jogando.
É isso que permite generalizar: perder uma vez por não bloquear ensina a bloquear em qualquer
posição, não só naquela.
"""

from functools import cache
from typing import NamedTuple

from ..jogo.tabuleiro import (
    LINHAS,
    Jogador,
    Tabuleiro,
    jogar,
    lances_vencedores,
    outro,
    tipo_da_casa,
)

CONCEITOS: tuple[str, ...] = (
    "fechar",
    "bloquear",
    "ignorar",
    "garfo",
    "antigarfo",
    "ameaca",
    "centro",
    "canto",
    "canto_oposto",
    "lateral",
)


class Descricao(NamedTuple):
    nome: str
    frase: str


DESCRICAO: dict[str, Descricao] = {
    "fechar": Descricao("Fechar a linha", "completar três em linha"),
    "bloquear": Descricao("Bloquear", "bloquear uma linha sua"),
    "ignorar": Descricao("Ignorar ameaça", "deixar uma linha sua aberta"),
    "garfo": Descricao("Garfo", "abrir duas ameaças de uma vez"),
    "antigarfo": Descricao("Desarmar garfo", "ocupar a casa onde você armaria um garfo"),
    "ameaca": Descricao("Ameaçar", "deixar duas em linha com a terceira livre"),
    "centro": Descricao("Centro", "tomar o centro"),
    "canto": Descricao("Canto", "jogar num canto"),
    "canto_oposto": Descricao("Canto oposto", "jogar no canto oposto ao seu"),
    "lateral": Descricao("Lateral", "jogar numa lateral"),
}

Tracos = tuple[int, ...]
"""Um 0 ou 1 para cada conceito, na ordem de CONCEITOS."""

OPOSTO = {0: 8, 2: 6, 6: 2, 8: 0}


def ameacas(t: Tabuleiro, j: Jogador) -> int:
    """Quantas linhas abertas (duas peças de `j` e a terceira vazia) existem."""
    n = 0
    for a, b, c in LINHAS:
        trio = (t[a], t[b], t[c])
        if trio.count(j) == 2 and trio.count(0) == 1:
            n += 1
    return n


@cache
def tracos(t: Tabuleiro, vez: Jogador, casa: int) -> Tracos:
    """Os conceitos presentes no lance `casa` de quem joga com `vez`."""
    rival = outro(vez)
    depois = jogar(t, casa, vez)
    minhas_vitorias = lances_vencedores(t, vez)
    vitorias_do_rival = lances_vencedores(t, rival)
    fecha = casa in minhas_vitorias
    bloqueia = casa in vitorias_do_rival
    antes = ameacas(t, vez)
    novas = 0 if fecha else ameacas(depois, vez) - antes
    tipo = tipo_da_casa(casa)
    garfo_do_rival = (
        not fecha
        and not bloqueia
        and ameacas(jogar(t, casa, rival), rival) - ameacas(t, rival) >= 2
    )
    return (
        int(fecha),
        int(bloqueia and not fecha),
        int(bool(vitorias_do_rival) and not bloqueia and not fecha),
        int(not fecha and ameacas(depois, vez) >= 2 and novas >= 1),
        int(garfo_do_rival),
        int(not fecha and novas >= 1),
        int(tipo == "centro"),
        int(tipo == "canto"),
        int(tipo == "canto" and t[OPOSTO[casa]] == rival),
        int(tipo == "lateral"),
    )


def presentes(f: Tracos) -> list[str]:
    return [c for c, x in zip(CONCEITOS, f, strict=True) if x]
