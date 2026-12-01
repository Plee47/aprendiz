"""O que a IA sabe sobre você: como você responde em cada posição, onde abre e seus hábitos.

É um modelo de frequências simples, por posição canônica, e por isso explicável.
"""

from dataclasses import dataclass, field

from ..jogo.simetria import ver
from ..jogo.tabuleiro import Jogador, Tabuleiro, lances_vencedores, livres, outro, tipo_da_casa

MINIMO_PARA_PREVER = 2


@dataclass
class Perfil:
    respostas: dict[str, list[int]] = field(default_factory=dict)
    """Quantas vezes você jogou em cada casa (canônica) de cada posição."""
    aberturas: dict[str, int] = field(
        default_factory=lambda: {"canto": 0, "centro": 0, "lateral": 0}
    )
    centro_livre: int = 0
    centro_tomado: int = 0
    ameacas: int = 0
    bloqueios: int = 0
    chances: int = 0
    chances_aproveitadas: int = 0


def registrar(p: Perfil, t: Tabuleiro, vez: Jogador, casa: int) -> None:
    """Anota um lance seu. `t` é o tabuleiro antes do lance."""
    v = ver(t, vez)
    contas = p.respostas.setdefault(v.chave, [0] * 9)
    contas[v.para_canonica(casa)] += 1

    if len(livres(t)) == 9:
        p.aberturas[tipo_da_casa(casa)] += 1
    if t[4] == 0:
        p.centro_livre += 1
        if casa == 4:
            p.centro_tomado += 1
    minhas = lances_vencedores(t, vez)
    if minhas:
        p.chances += 1
        if casa in minhas:
            p.chances_aproveitadas += 1
    else:
        dela = lances_vencedores(t, outro(vez))
        if dela:
            p.ameacas += 1
            if casa in dela:
                p.bloqueios += 1


@dataclass(frozen=True)
class Previsao:
    casa: int
    confianca: float
    vezes: int


def prever(p: Perfil, t: Tabuleiro, vez: Jogador) -> Previsao | None:
    """Onde você costuma jogar nesta posição, se a IA já viu o bastante para arriscar."""
    v = ver(t, vez)
    contas = p.respostas.get(v.chave)
    if not contas:
        return None
    vezes = sum(contas)
    if vezes < MINIMO_PARA_PREVER:
        return None
    melhor = max(range(9), key=lambda i: (contas[i], -i))
    casa = v.para_real(melhor)
    if t[casa] != 0:
        return None
    return Previsao(casa, contas[melhor] / vezes, vezes)


@dataclass(frozen=True)
class Habito:
    texto: str
    forca: float


def _pct(a: int, b: int) -> int:
    return round(100 * a / b)


def habitos(p: Perfil) -> list[Habito]:
    """Hábitos com amostra suficiente, do mais marcante ao menos."""
    lista = []
    abriu = sum(p.aberturas.values())
    if abriu >= 3:
        tipo, n = max(p.aberturas.items(), key=lambda x: x[1])
        onde = {"canto": "num canto", "centro": "no centro", "lateral": "numa lateral"}[tipo]
        lista.append(Habito(f"Você abre {onde} em {_pct(n, abriu)}% das partidas.", n / abriu))
    if p.centro_livre >= 4:
        f = p.centro_tomado / p.centro_livre
        pct = _pct(p.centro_tomado, p.centro_livre)
        texto = (
            f"Quando o centro está livre, você o toma em {pct}% das vezes."
            if f >= 0.5
            else f"Você costuma deixar o centro livre: só o toma em {pct}% das vezes."
        )
        lista.append(Habito(texto, abs(f - 0.5) * 2))
    if p.ameacas >= 3:
        f = p.bloqueios / p.ameacas
        texto = (
            f"Você bloqueia {_pct(p.bloqueios, p.ameacas)}% das minhas ameaças. "
            "Difícil te pegar assim."
            if f >= 0.8
            else f"Você deixou passar {p.ameacas - p.bloqueios} de {p.ameacas} ameaças minhas."
        )
        lista.append(Habito(texto, f if f >= 0.8 else 1 - f))
    if p.chances >= 3:
        pct = _pct(p.chances_aproveitadas, p.chances)
        lista.append(
            Habito(
                f"Quando pode fechar uma linha, você fecha em {pct}% das vezes.",
                p.chances_aproveitadas / p.chances,
            )
        )
    return sorted(lista, key=lambda h: h.forca, reverse=True)


def posicoes_observadas(p: Perfil) -> int:
    """Quantas posições diferentes a IA já te viu jogar."""
    return len(p.respostas)
