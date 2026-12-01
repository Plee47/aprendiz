"""Transforma os números da IA em frases.

Toda frase sai do que ela de fato calculou: nada de explicação inventada depois do lance.
"""

from dataclasses import dataclass
from typing import Literal

from ..jogo.tabuleiro import Jogador, nome_da_casa, outro
from .cerebro import Aprendizado, Decisao, Memoria
from .conceitos import CONCEITOS, DESCRICAO


def numero(v: float, casas: int = 2) -> str:
    """Número com vírgula e sinal: +0,62, −0,30. Zero fica sem sinal."""
    arredondado = round(abs(v), casas)
    texto = f"{arredondado:.{casas}f}".replace(".", ",")
    if arredondado == 0:
        return texto
    return ("+" if v > 0 else "−") + texto


def porcento(v: float) -> str:
    return f"{round(v * 100)}%"


def _vezes(n: int) -> str:
    return "uma vez" if n == 1 else f"{n} vezes"


TipoDePensamento = Literal[
    "curiosa",
    "conceito",
    "lembranca",
    "leitura",
    "duvida",
    "aviso",
    "erro",
    "copia",
    "reforco",
    "precisao",
]


@dataclass(frozen=True)
class Pensamento:
    tipo: TipoDePensamento
    texto: str
    conceito: str | None = None


def explicar_lance(d: Decisao, m: Memoria) -> list[Pensamento]:
    """Por que a IA escolheu o lance que escolheu."""
    escolhida = d.escolhida
    favorita = max(d.opcoes, key=lambda o: o.nota)
    onde = nome_da_casa(d.casa)

    if all(abs(o.nota) < 1e-6 for o in d.opcoes):
        texto = (
            f"Ainda não sei nada sobre este jogo. Joguei no {onde} só para ver o que acontece."
            if m.partidas == 0
            else f"Nada do que aprendi se aplica aqui. Joguei no {onde} para descobrir."
        )
        return [Pensamento("curiosa", texto)]

    if escolhida.casa != favorita.casa and favorita.nota - escolhida.nota > 0.1:
        chance = porcento(escolhida.prob)
        frases = (
            f"Arrisquei o {onde}, que não era meu favorito (dava {chance} de chance a ele). "
            "Testar o diferente é como eu descubro coisas.",
            f"Meu favorito era o {nome_da_casa(favorita.casa)}, mas fui no {onde} para ver o "
            "que acontece. Ainda sou curiosa.",
            f"Lance de teste: o {onde} tinha só {chance} de chance. "
            "Se der certo, aprendo algo novo.",
        )
        return [Pensamento("curiosa", frases[(m.partidas + d.casa) % len(frases)])]

    # A maior razão a favor do lance: um conceito, a lembrança da posição ou a leitura de você.
    razoes: list[tuple[float, Pensamento]] = []
    for c, f in zip(CONCEITOS, escolhida.base.tracos, strict=True):
        if f and m.w[c] > 0.05:
            quando = m.descobertas.get(c)
            origem = f"Aprendi isso na partida {quando}" if quando else "Estou aprendendo isso"
            texto = (
                f"Joguei no {onde} para {DESCRICAO[c].frase}. {origem}, e hoje vale "
                f"{numero(m.w[c])} para mim."
            )
            razoes.append((m.w[c], Pensamento("conceito", texto, c)))
    if escolhida.base.lembranca > 0.05 and escolhida.base.visitas > 0:
        texto = (
            f"Eu me lembro desta posição: já joguei no {onde} aqui "
            f"{_vezes(escolhida.base.visitas)} e deu certo."
        )
        razoes.append((escolhida.base.lembranca, Pensamento("lembranca", texto)))
    leitura = escolhida.leitura
    ganho_da_leitura = escolhida.nota - escolhida.base.total
    if leitura and ganho_da_leitura > 0.05:
        texto = (
            f"Depois deste lance, você costuma responder no {nome_da_casa(leitura.resposta)} "
            f"({leitura.vezes} vezes até agora). Contando com isso, o {onde} ficou melhor para mim."
        )
        razoes.append((ganho_da_leitura, Pensamento("leitura", texto)))

    saida: list[Pensamento] = []
    if razoes:
        saida.append(max(razoes, key=lambda r: r[0])[1])
    else:
        saida.append(
            Pensamento(
                "duvida",
                f"Ainda estou em dúvida aqui: nenhum lance se destacou. Fiquei com o {onde}.",
            )
        )

    # O que ela evitou de propósito.
    evitadas = [o for o in d.opcoes if o.casa != d.casa and o.nota < -0.2]
    if evitadas:
        evitada = min(evitadas, key=lambda o: o.nota)
        ruins = [
            c for c, f in zip(CONCEITOS, evitada.base.tracos, strict=True) if f and m.w[c] < -0.1
        ]
        lugar = nome_da_casa(evitada.casa)
        if ruins:
            ruim = min(ruins, key=lambda c: m.w[c])
            texto = (
                f"Evitei o {lugar}: seria {DESCRICAO[ruim].frase}, e isso já me custou partidas "
                f"({numero(m.w[ruim])})."
            )
        else:
            texto = f"Evitei o {lugar}: lembro de perder depois de jogar ali nesta posição."
        saida.append(Pensamento("aviso", texto))
    return saida


def explicar_aprendizado(
    a: Aprendizado,
    m: Memoria,
    ia: Jogador,
    fim: int,
    precisao_antes: float,
    precisao_depois: float,
) -> list[Pensamento]:
    """O que a IA aprendeu com a partida que acabou."""
    licoes = []
    minhas = [x for x in a.ajustes if x.lance.vez == ia]
    suas = [x for x in a.ajustes if x.lance.vez == outro(ia)]

    if fim == outro(ia):
        if minhas and suas:
            ultima, vencedor = minhas[-1], suas[-1]
            licoes.append(
                Pensamento(
                    "erro",
                    f"Meu erro: joguei no {nome_da_casa(ultima.lance.casa)} e você fechou a "
                    f"linha no {nome_da_casa(vencedor.lance.casa)}. Aquele lance caiu de "
                    f"{numero(ultima.antes)} para {numero(ultima.depois)}.",
                )
            )
            licoes.append(
                Pensamento(
                    "copia", "Também anotei o seu lance vencedor. Da próxima vez, quem usa sou eu."
                )
            )
    elif fim == ia:
        licoes.append(
            Pensamento(
                "reforco", f"Ganhei. Reforcei os {len(minhas)} lances que me trouxeram até aqui."
            )
        )
    else:
        licoes.append(
            Pensamento(
                "reforco",
                "Empate. Ninguém errou feio: os lances desta partida valem um pouco mais agora.",
            )
        )

    for c in a.novos_conceitos:
        juizo = "vale a pena" if m.w[c] > 0 else "é perigoso"
        licoes.append(
            Pensamento(
                "conceito",
                f"Conceito novo: {DESCRICAO[c].nome}. Agora sei que {DESCRICAO[c].frase} "
                f"{juizo} ({numero(m.w[c])}).",
                c,
            )
        )

    mudancas = [
        (c, m.w[c] - a.pesos_antes[c])
        for c in CONCEITOS
        if c not in a.novos_conceitos and abs(m.w[c] - a.pesos_antes[c]) >= 0.03
    ]
    mudancas.sort(key=lambda x: abs(x[1]), reverse=True)
    for c, delta in mudancas[:2]:
        sentido = "subiu" if delta > 0 else "caiu"
        licoes.append(
            Pensamento(
                "conceito",
                f"{DESCRICAO[c].nome} {sentido}: de {numero(a.pesos_antes[c])} para "
                f"{numero(m.w[c])}.",
                c,
            )
        )

    ganho = precisao_depois - precisao_antes
    if abs(ganho) >= 0.005:
        sentido = "subiu" if ganho > 0 else "caiu"
        licoes.append(
            Pensamento(
                "precisao",
                f"Minha precisão {sentido} de {porcento(precisao_antes)} para "
                f"{porcento(precisao_depois)}.",
            )
        )
    return licoes
