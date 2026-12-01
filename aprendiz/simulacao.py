"""Jogadores simulados e partidas automáticas, para testar e calibrar o aprendizado."""

import random
from collections.abc import Callable
from typing import Literal

from .ia.cerebro import RITMO, Lance, Memoria, Ritmo, aprender, escolher
from .ia.perfil import Perfil, registrar
from .jogo.tabuleiro import (
    VAZIO,
    Jogador,
    Tabuleiro,
    jogar,
    lances_vencedores,
    livres,
    outro,
    resultado,
)

Estrategia = Callable[[Tabuleiro, Jogador, random.Random], int]


def humano(t: Tabuleiro, vez: Jogador, rng: random.Random) -> int:
    """Uma pessoa casual: quase sempre fecha e bloqueia linhas, gosta de centro e cantos."""
    ganhar = lances_vencedores(t, vez)
    if ganhar and rng.random() < 0.9:
        return rng.choice(ganhar)
    bloquear = lances_vencedores(t, outro(vez))
    if bloquear and rng.random() < 0.8:
        return rng.choice(bloquear)
    if t[4] == 0 and rng.random() < 0.5:
        return 4
    cantos = [c for c in (0, 2, 6, 8) if t[c] == 0]
    if cantos and rng.random() < 0.6:
        return rng.choice(cantos)
    return rng.choice(livres(t))


def acaso(t: Tabuleiro, vez: Jogador, rng: random.Random) -> int:
    return rng.choice(livres(t))


Desfecho = Literal["ganhou", "empatou", "perdeu"]


def partida(
    m: Memoria,
    rival: Estrategia,
    ia_comeca: bool,
    rng: random.Random,
    ritmo: Ritmo = RITMO,
    perfil: Perfil | None = None,
) -> Desfecho:
    """Uma partida da IA contra uma estratégia, já com o aprendizado no fim.

    Com um perfil, a IA anota os lances do rival e usa os hábitos dele.
    Devolve o resultado do ponto de vista da IA.
    """
    ia: Jogador = 2
    t = VAZIO
    vez: Jogador = ia if ia_comeca else 1
    lances: list[Lance] = []
    fim = None
    while fim is None:
        if vez == ia:
            casa = escolher(m, t, vez, perfil, rng.random).casa
        else:
            casa = rival(t, vez, rng)
            if perfil is not None:
                registrar(perfil, t, vez, casa)
        lances.append(Lance(t, vez, casa))
        t = jogar(t, casa, vez)
        fim = resultado(t)
        vez = outro(vez)
    aprender(m, lances, fim, ritmo)
    if fim == 0:
        return "empatou"
    return "ganhou" if fim == ia else "perdeu"
