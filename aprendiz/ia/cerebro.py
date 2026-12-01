"""O cérebro da IA, aprendido por reforço (Monte Carlo) com duas memórias.

- **Conceitos:** um peso para cada conceito que ela percebe num lance (bloquear, tomar o centro,
  armar um garfo...). Generaliza: o que aprende numa posição vale em todas.
- **Lembranças:** um ajuste fino por posição exata (na forma canônica, vista por quem joga), para
  os detalhes que os conceitos não capturam, como armadilhas específicas.

O valor de um lance é a soma dos pesos dos seus conceitos mais a lembrança daquela posição.
No começo tudo vale 0 e ela joga ao acaso. No fim de cada partida, cada lance jogado, dela e seu,
puxa o valor na direção do resultado: +1 para quem ganhou, -1 para quem perdeu, um pouco acima
de 0 no empate. Lances do começo da partida recebem menos crédito que os do fim.
"""

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import cache

from ..jogo.perfeito import todas_as_posicoes, valores_dos_lances
from ..jogo.simetria import ver
from ..jogo.tabuleiro import Jogador, Tabuleiro, jogar, livres, outro, resultado
from .conceitos import CONCEITOS, Tracos, tracos
from .perfil import Perfil, prever

GAMA = 0.9
"""Desconto por lance: o último lance de cada jogador leva o crédito inteiro."""
VALOR_EMPATE = 0.3
"""Empatar é melhor que perder, e um pouco melhor que nada."""
LIMIAR_CONCEITO = 0.25
"""A partir deste peso (positivo ou negativo) um conceito conta como aprendido."""


@dataclass(frozen=True)
class Ritmo:
    conceitos: float = 0.2
    """Taxa de aprendizado dos conceitos."""
    lembrancas: float = 0.3
    """Taxa de aprendizado das lembranças de posição."""


RITMO = Ritmo()


@dataclass
class Memoria:
    w: dict[str, float] = field(default_factory=lambda: dict.fromkeys(CONCEITOS, 0.0))
    q: dict[str, list[float]] = field(default_factory=dict)
    """Lembranças: ajuste de valor por posição canônica e casa."""
    n: dict[str, list[int]] = field(default_factory=dict)
    """Quantas vezes cada lance foi visto em cada posição."""
    partidas: int = 0
    descobertas: dict[str, int] = field(default_factory=dict)
    """Em que partida cada conceito passou a contar."""

    def pesos(self) -> tuple[float, ...]:
        return tuple(self.w[c] for c in CONCEITOS)


def temperatura(partidas: int) -> float:
    """Quanto a IA arrisca lances fora do favorito.

    Cai a cada partida: ela começa curiosa e fica mais firme conforme acumula experiência.
    """
    return max(0.04, 0.5 * 0.88**partidas)


def produto(w: Sequence[float], f: Tracos) -> float:
    return sum(a * b for a, b in zip(w, f, strict=True))


@dataclass
class ValorDoLance:
    conceitos: float
    lembranca: float
    visitas: int
    tracos: Tracos

    @property
    def total(self) -> float:
        return self.conceitos + self.lembranca


def valor_do_lance(m: Memoria, t: Tabuleiro, vez: Jogador, casa: int) -> ValorDoLance:
    v = ver(t, vez)
    i = v.para_canonica(casa)
    f = tracos(t, vez, casa)
    q = m.q.get(v.chave)
    n = m.n.get(v.chave)
    return ValorDoLance(
        conceitos=produto(m.pesos(), f),
        lembranca=q[i] if q else 0.0,
        visitas=n[i] if n else 0,
        tracos=f,
    )


@dataclass(frozen=True)
class Leitura:
    """O que a IA espera que você responda e quanto a posição vale para ela depois disso."""

    resposta: int
    confianca: float
    vezes: int
    depois: float
    peso: float


@dataclass
class Opcao:
    casa: int
    base: ValorDoLance
    nota: float
    """O valor usado para escolher: o do lance, ajustado pela leitura de você."""
    leitura: Leitura | None = None
    prob: float = 0.0


def softmax(notas: Sequence[float], tau: float) -> list[float]:
    maximo = max(notas)
    pesos = [math.exp((x - maximo) / tau) for x in notas]
    soma = sum(pesos)
    return [p / soma for p in pesos]


def _melhor_valor(m: Memoria, t: Tabuleiro, vez: Jogador) -> float:
    casas = livres(t)
    return max(valor_do_lance(m, t, vez, c).total for c in casas) if casas else 0.0


def _ler(m: Memoria, perfil: Perfil, depois_do_lance: Tabuleiro, vez: Jogador) -> Leitura | None:
    """Olha um lance à frente, contando com o hábito do rival nesta posição."""
    rival = outro(vez)
    p = prever(perfil, depois_do_lance, rival)
    if p is None:
        return None
    t2 = jogar(depois_do_lance, p.casa, rival)
    r = resultado(t2)
    if r is None:
        depois = _melhor_valor(m, t2, vez)
    elif r == 0:
        depois = VALOR_EMPATE
    else:
        depois = 1.0 if r == vez else -1.0
    # Confia mais no hábito quanto mais firme e mais visto ele for, até metade do peso.
    peso = 0.5 * p.confianca * min(1.0, p.vezes / 3)
    return Leitura(p.casa, p.confianca, p.vezes, depois, peso)


def avaliar(m: Memoria, t: Tabuleiro, vez: Jogador, perfil: Perfil | None = None) -> list[Opcao]:
    """Avalia cada lance possível e a chance de a IA escolher cada um.

    Com um perfil do rival, olha um lance à frente usando os hábitos dele.
    """
    opcoes = []
    for casa in livres(t):
        base = valor_do_lance(m, t, vez, casa)
        nota = base.total
        leitura = None
        depois_do_lance = jogar(t, casa, vez)
        if perfil is not None and resultado(depois_do_lance) is None:
            leitura = _ler(m, perfil, depois_do_lance, vez)
            if leitura:
                nota = base.total + leitura.peso * (leitura.depois - base.total)
        opcoes.append(Opcao(casa, base, nota, leitura))
    probs = softmax([o.nota for o in opcoes], temperatura(m.partidas))
    for o, p in zip(opcoes, probs, strict=True):
        o.prob = p
    return opcoes


@dataclass
class Decisao:
    casa: int
    opcoes: list[Opcao]

    @property
    def escolhida(self) -> Opcao:
        return next(o for o in self.opcoes if o.casa == self.casa)


def escolher(
    m: Memoria,
    t: Tabuleiro,
    vez: Jogador,
    perfil: Perfil | None = None,
    aleatorio: Callable[[], float] = random.random,
) -> Decisao:
    opcoes = avaliar(m, t, vez, perfil)
    sorteio = aleatorio()
    for o in opcoes:
        sorteio -= o.prob
        if sorteio <= 0:
            return Decisao(o.casa, opcoes)
    return Decisao(opcoes[-1].casa, opcoes)


@dataclass(frozen=True)
class Lance:
    tab: Tabuleiro
    vez: Jogador
    casa: int


@dataclass
class Ajuste:
    lance: Lance
    antes: float
    depois: float
    alvo: float


@dataclass
class Aprendizado:
    ajustes: list[Ajuste]
    pesos_antes: dict[str, float]
    novos_conceitos: list[str]


def aprender(m: Memoria, partida: Sequence[Lance], fim: int, ritmo: Ritmo = RITMO) -> Aprendizado:
    """Aprende com uma partida terminada e altera a memória.

    Cada lance puxa o seu valor na direção do resultado, dividindo a correção entre os conceitos
    presentes e a lembrança da posição.
    """
    pesos_antes = dict(m.w)
    ajustes = []
    for idx, lance in enumerate(partida):
        restantes = sum(1 for x in partida[idx + 1 :] if x.vez == lance.vez)
        recompensa = VALOR_EMPATE if fim == 0 else (1.0 if fim == lance.vez else -1.0)
        alvo = recompensa * GAMA**restantes
        antes = valor_do_lance(m, lance.tab, lance.vez, lance.casa)
        erro = alvo - antes.total
        # Atualização normalizada: a correção total nos conceitos não explode com muitos traços.
        norma = 1 + sum(antes.tracos)
        for c, f in zip(CONCEITOS, antes.tracos, strict=True):
            if f:
                m.w[c] += ritmo.conceitos * erro * f / norma
        v = ver(lance.tab, lance.vez)
        q = m.q.setdefault(v.chave, [0.0] * 9)
        n = m.n.setdefault(v.chave, [0] * 9)
        i = v.para_canonica(lance.casa)
        q[i] += ritmo.lembrancas * erro
        n[i] += 1
        depois = valor_do_lance(m, lance.tab, lance.vez, lance.casa).total
        ajustes.append(Ajuste(lance, antes.total, depois, alvo))
    m.partidas += 1
    novos = [c for c in CONCEITOS if c not in m.descobertas and abs(m.w[c]) >= LIMIAR_CONCEITO]
    for c in novos:
        m.descobertas[c] = m.partidas
    return Aprendizado(ajustes, pesos_antes, novos)


def posicoes_conhecidas(m: Memoria) -> int:
    return len(m.n)


@dataclass(frozen=True)
class Questao:
    """Uma posição em que dá para errar, com os lances e quais deles são perfeitos."""

    chave: str
    casas: tuple[int, ...]
    canonicas: tuple[int, ...]
    tracos: tuple[Tracos, ...]
    certos: tuple[bool, ...]


@cache
def gabarito() -> tuple[Questao, ...]:
    """As posições do jogo em que existe lance errado, com a resposta do minimax.

    Se todo lance serve, não há o que medir, então essas posições ficam de fora.
    """
    lista = []
    for p in todas_as_posicoes():
        valores = valores_dos_lances(p.tab, p.vez)
        melhor = max(valores.values())
        if all(v == melhor for v in valores.values()):
            continue
        v = ver(p.tab, p.vez)
        casas = tuple(valores)
        lista.append(
            Questao(
                chave=v.chave,
                casas=casas,
                canonicas=tuple(v.para_canonica(c) for c in casas),
                tracos=tuple(tracos(p.tab, p.vez, c) for c in casas),
                certos=tuple(valores[c] == melhor for c in casas),
            )
        )
    return tuple(lista)


def precisao(m: Memoria) -> float:
    """A chance de a IA jogar um lance perfeito, do jeito que ela joga de verdade.

    Conta só as posições do jogo em que existe lance errado, e usa a curiosidade que ela ainda
    tem. Por isso a precisão sobe tanto quando ela aprende quanto quando fica mais firme.
    """
    w = m.pesos()
    tau = temperatura(m.partidas)
    soma = 0.0
    questoes = gabarito()
    for g in questoes:
        q = m.q.get(g.chave)
        notas = [
            produto(w, f) + (q[i] if q else 0.0) for f, i in zip(g.tracos, g.canonicas, strict=True)
        ]
        probs = softmax(notas, tau)
        soma += sum(p for p, certo in zip(probs, g.certos, strict=True) if certo)
    return soma / len(questoes)
