"""Imprime a curva de aprendizado da IA contra um jogador casual simulado.

Serve para calibrar o ritmo de aprendizado: a ideia é a IA perder a maioria das primeiras
rodadas e ir endurecendo ao longo das vinte primeiras.

    python scripts/calibrar.py
    python scripts/calibrar.py --ritmo 0.2,0.3 --ritmo 0.1,0.5 --sementes 10
"""

import argparse
import random
import sys

from aprendiz.ia.cerebro import RITMO, Memoria, Ritmo, precisao
from aprendiz.ia.perfil import Perfil
from aprendiz.simulacao import humano, partida

BLOCOS = (5, 10, 15, 20, 30, 40, 60)


def curva(ritmo: Ritmo, sementes: int) -> list[tuple[int, float, float]]:
    perdas = [0] * len(BLOCOS)
    jogos = [0] * len(BLOCOS)
    prec = [0.0] * len(BLOCOS)
    for s in range(sementes):
        rng = random.Random(s + 1)
        m = Memoria()
        perfil = Perfil()
        n = 0
        for b, ate in enumerate(BLOCOS):
            while n < ate:
                if partida(m, humano, n % 2 == 1, rng, ritmo, perfil) == "perdeu":
                    perdas[b] += 1
                jogos[b] += 1
                n += 1
            prec[b] += precisao(m)
    return [(ate, perdas[b] / jogos[b], prec[b] / sementes) for b, ate in enumerate(BLOCOS)]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--ritmo", action="append", help="conceitos,lembrancas")
    args.add_argument("--sementes", type=int, default=30)
    a = args.parse_args()
    ritmos = [Ritmo(*map(float, r.split(","))) for r in a.ritmo] if a.ritmo else [RITMO]
    print(f"precisão de quem joga ao acaso: {precisao(Memoria()):.0%}")
    for ritmo in ritmos:
        print(f"\nconceitos {ritmo.conceitos} · lembranças {ritmo.lembrancas}")
        print("rodadas | IA perde | precisão")
        for ate, perde, p in curva(ritmo, a.sementes):
            print(f"até {ate:>3} | {perde:>8.0%} | {p:>8.0%}")


if __name__ == "__main__":
    main()
