"""Regras do jogo da velha. Casas numeradas de 0 a 8, linha por linha.

O tabuleiro é uma tupla de 9 números: 0 para casa vazia, 1 para o X e 2 para a bola.
Tuplas são imutáveis, então cada lance gera um tabuleiro novo e dá para guardar posições
em dicionários e caches sem cuidado extra.
"""

from typing import Literal

Jogador = Literal[1, 2]
Tabuleiro = tuple[int, ...]

XIS: Jogador = 1
BOLA: Jogador = 2

LINHAS: tuple[tuple[int, int, int], ...] = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)

VAZIO: Tabuleiro = (0,) * 9


def outro(j: Jogador) -> Jogador:
    return BOLA if j == XIS else XIS


def livres(t: Tabuleiro) -> list[int]:
    return [i for i in range(9) if t[i] == 0]


def jogar(t: Tabuleiro, casa: int, j: Jogador) -> Tabuleiro:
    if t[casa] != 0:
        raise ValueError(f"casa {casa} ocupada")
    return t[:casa] + (j,) + t[casa + 1 :]


def vencedor(t: Tabuleiro) -> tuple[Jogador, tuple[int, int, int]] | None:
    """Quem fechou uma linha e qual foi ela, ou None."""
    for linha in LINHAS:
        a, b, c = linha
        if t[a] != 0 and t[a] == t[b] == t[c]:
            return t[a], linha
    return None


def resultado(t: Tabuleiro) -> int | None:
    """Resultado de uma partida terminada: quem venceu, ou 0 para empate.

    None se a partida ainda está em andamento.
    """
    v = vencedor(t)
    if v:
        return v[0]
    return 0 if 0 not in t else None


def lances_vencedores(t: Tabuleiro, j: Jogador) -> list[int]:
    """Casas que completam uma linha para `j` neste lance."""
    casas = []
    for a, b, c in LINHAS:
        trio = (t[a], t[b], t[c])
        if trio.count(j) == 2 and trio.count(0) == 1:
            casas.append((a, b, c)[trio.index(0)])
    return sorted(set(casas))


NOMES = (
    "canto de cima à esquerda",
    "meio de cima",
    "canto de cima à direita",
    "meio da esquerda",
    "centro",
    "meio da direita",
    "canto de baixo à esquerda",
    "meio de baixo",
    "canto de baixo à direita",
)


def nome_da_casa(casa: int) -> str:
    return NOMES[casa]


TipoDeCasa = Literal["canto", "centro", "lateral"]


def tipo_da_casa(casa: int) -> TipoDeCasa:
    if casa == 4:
        return "centro"
    return "canto" if casa % 2 == 0 else "lateral"
