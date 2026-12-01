"""Um tabuleiro girado ou espelhado é a mesma situação.

A IA guarda cada posição uma vez só, na forma "canônica", e por isso aprende até oito vezes
mais rápido com cada partida.
"""

from dataclasses import dataclass
from functools import cache

from .tabuleiro import Jogador, Tabuleiro

Transformacao = tuple[int, ...]

IDENTIDADE: Transformacao = (0, 1, 2, 3, 4, 5, 6, 7, 8)
GIRO: Transformacao = (6, 3, 0, 7, 4, 1, 8, 5, 2)
ESPELHO: Transformacao = (2, 1, 0, 5, 4, 3, 8, 7, 6)


def compor(a: Transformacao, b: Transformacao) -> Transformacao:
    """novo[i] = velho[a[b[i]]]"""
    return tuple(a[j] for j in b)


_giros = [IDENTIDADE]
for _ in range(3):
    _giros.append(compor(_giros[-1], GIRO))

SIMETRIAS: tuple[Transformacao, ...] = tuple(_giros) + tuple(compor(g, ESPELHO) for g in _giros)


@dataclass(frozen=True)
class Visao:
    """A posição vista por quem vai jogar.

    `chave` usa "m" para as minhas peças, "o" para as do outro e "." para casa vazia.
    `t[i]` diz qual casa do tabuleiro real corresponde à casa i da forma canônica.
    """

    chave: str
    t: Transformacao

    def para_canonica(self, casa: int) -> int:
        return self.t.index(casa)

    def para_real(self, i: int) -> int:
        return self.t[i]


@cache
def ver(tab: Tabuleiro, vez: Jogador) -> Visao:
    """A forma canônica: entre as oito simetrias, a de menor chave."""
    simbolos = {0: ".", vez: "m", 3 - vez: "o"}
    melhor: Visao | None = None
    for t in SIMETRIAS:
        chave = "".join(simbolos[tab[t[i]]] for i in range(9))
        if melhor is None or chave < melhor.chave:
            melhor = Visao(chave, t)
    assert melhor is not None
    return melhor
