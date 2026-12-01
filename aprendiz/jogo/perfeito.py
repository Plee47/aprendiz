"""Jogo perfeito por minimax.

A IA não usa isto para jogar. Serve para a dica do jogador e para medir, com honestidade,
quanto a IA já aprendeu (a "precisão").
"""

from dataclasses import dataclass
from functools import cache

from .simetria import ver
from .tabuleiro import VAZIO, Jogador, Tabuleiro, jogar, livres, outro, resultado


@cache
def _valor_canonico(chave: str) -> int:
    # A chave já está vista por quem joga ("m" sou eu), então o valor não depende do jogador.
    tab = tuple({"m": 1, "o": 2, ".": 0}[c] for c in chave)
    return _valor(tab, 1)


def _valor(t: Tabuleiro, vez: Jogador) -> int:
    melhor = -2
    for c in livres(t):
        depois = jogar(t, c, vez)
        r = resultado(depois)
        v = (1 if r == vez else 0) if r is not None else -valor(depois, outro(vez))
        melhor = max(melhor, v)
        if melhor == 1:
            break
    return melhor


def valor(t: Tabuleiro, vez: Jogador) -> int:
    """Valor da posição para quem vai jogar, com jogo perfeito dos dois.

    1 ganha, 0 empata, -1 perde.
    """
    r = resultado(t)
    if r is not None:
        return 0 if r == 0 else (1 if r == vez else -1)
    return _valor_canonico(ver(t, vez).chave)


def valores_dos_lances(t: Tabuleiro, vez: Jogador) -> dict[int, int]:
    """Valor de cada lance possível para quem vai jogar."""
    return {c: -valor(jogar(t, c, vez), outro(vez)) for c in livres(t)}


def lances_perfeitos(t: Tabuleiro, vez: Jogador) -> list[int]:
    """Os lances perfeitos. Entre os que ganham, prefere os que ganham já."""
    valores = valores_dos_lances(t, vez)
    maximo = max(valores.values())
    bons = [c for c, v in valores.items() if v == maximo]
    imediatos = [c for c in bons if resultado(jogar(t, c, vez)) == vez]
    return imediatos or bons


@dataclass(frozen=True)
class Posicao:
    tab: Tabuleiro
    vez: Jogador


@cache
def todas_as_posicoes() -> tuple[Posicao, ...]:
    """Todas as posições alcançáveis em que ainda há lance, uma por forma canônica."""
    vistas: set[str] = set()
    lista: list[Posicao] = []
    pilha: list[Posicao] = [Posicao(VAZIO, 1)]
    while pilha:
        p = pilha.pop()
        if resultado(p.tab) is not None:
            continue
        chave = ver(p.tab, p.vez).chave
        if chave in vistas:
            continue
        vistas.add(chave)
        lista.append(p)
        for c in livres(p.tab):
            pilha.append(Posicao(jogar(p.tab, c, p.vez), outro(p.vez)))
    return tuple(lista)
