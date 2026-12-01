"""A curva de aprendizado: precisão da IA por rodada, com os níveis e o resultado de cada rodada."""

from pyodide.ffi import create_proxy

from aprendiz.ia.explicacao import porcento
from aprendiz.progresso import NIVEIS, Rodada

NOME_RESULTADO = {"vitoria": "você venceu", "empate": "empate", "derrota": "ela venceu"}
LEGENDA = (
    '<span><i class="l-linha"></i>Precisão da IA</span>'
    '<span><i class="l-vitoria"></i>Você venceu</span>'
    '<span><i class="l-empate"></i>Empate</span>'
    '<span><i class="l-derrota"></i>Ela venceu</span>'
)

_proxies = []


def desenhar_evolucao(caixa, rodadas: list[Rodada], precisao_inicial: float) -> None:
    for p in _proxies:
        p.destroy()
    _proxies.clear()
    if not rodadas:
        caixa.innerHTML = (
            '<p class="vazio">Jogue a primeira rodada para ver a curva de aprendizado '
            "aparecer aqui.</p>"
        )
        return

    largura = max(280, caixa.clientWidth)
    altura = 230
    cima, dir_, baixo, esq = 14, 96, 44, 40
    w = largura - esq - dir_
    h = altura - cima - baixo
    precisoes = [precisao_inicial] + [r.precisao for r in rodadas]
    ultimo = len(precisoes) - 1

    def x(i: int) -> float:
        return esq + (i / ultimo) * w if ultimo else esq

    y_min = 0.3

    def y(p: float) -> float:
        return cima + (1 - (max(p, y_min) - y_min) / (1 - y_min)) * h

    partes = []
    # Níveis como linhas de referência, com rótulos de baixo para cima sem encostar.
    ultimo_rotulo = float("inf")
    for n in NIVEIS[1:]:
        yy = y(n.minimo)
        partes.append(f'<line x1="{esq}" x2="{esq + w}" y1="{yy}" y2="{yy}" class="g-nivel"/>')
        yt = min(yy + 4, ultimo_rotulo - 13)
        ultimo_rotulo = yt
        partes.append(f'<text x="{esq + w + 8}" y="{yt}" class="g-rotulo">{n.nome}</text>')
    for p in (0.4, 0.6, 0.8, 1):
        partes.append(
            f'<text x="{esq - 8}" y="{y(p) + 4}" class="g-eixo" text-anchor="end">'
            f"{porcento(p)}</text>"
        )

    caminho = "".join(f"{'L' if i else 'M'}{x(i):.1f},{y(p):.1f}" for i, p in enumerate(precisoes))
    partes.append(
        f'<path d="{caminho}L{x(ultimo):.1f},{cima + h}L{x(0):.1f},{cima + h}Z" class="g-area"/>'
    )
    partes.append(f'<path d="{caminho}" class="g-linha"/>')
    partes.append(
        f'<circle cx="{x(ultimo):.1f}" cy="{y(precisoes[-1]):.1f}" r="4.5" class="g-ponto"/>'
    )

    # Resultado de cada rodada, numa faixa embaixo.
    faixa_y = cima + h + 18
    lado = max(4, min(12, w / len(precisoes) - 2))
    for i, r in enumerate(rodadas, start=1):
        partes.append(
            f'<rect x="{x(i) - lado / 2:.1f}" y="{faixa_y}" width="{lado:.1f}" '
            f'height="{lado:.1f}" rx="2" class="g-res g-{r.resultado}"/>'
        )

    partes.append(f'<line y1="{cima}" y2="{cima + h}" class="g-guia" visibility="hidden"/>')
    partes.append(
        f'<rect class="g-alvo" x="{esq - 10}" y="0" width="{w + 20}" height="{altura}" '
        'fill="transparent"/>'
    )
    rotulo = (
        f"Precisão da IA ao longo de {len(rodadas)} rodadas: de {porcento(precisao_inicial)} "
        f"para {porcento(rodadas[-1].precisao)}."
    )
    caixa.innerHTML = (
        f'<div class="g-legenda">{LEGENDA}</div>'
        f'<svg viewBox="0 0 {largura} {altura}" width="{largura}" height="{altura}" '
        f'role="img" aria-label="{rotulo}">{"".join(partes)}</svg>'
        '<div class="g-dica" hidden></div>'
    )

    svg = caixa.querySelector("svg")
    guia = svg.querySelector(".g-guia")
    dica = caixa.querySelector(".g-dica")

    def mover(ev) -> None:
        r = svg.getBoundingClientRect()
        px = (ev.clientX - r.left) / r.width * largura
        i = max(1, min(ultimo, round((px - esq) / w * ultimo)))
        rod = rodadas[i - 1]
        guia.setAttribute("x1", str(x(i)))
        guia.setAttribute("x2", str(x(i)))
        guia.setAttribute("visibility", "visible")
        dica.hidden = False
        dica.innerHTML = (
            f"<b>Rodada {i}</b><span>{NOME_RESULTADO[rod.resultado]}</span>"
            f"<span>precisão {porcento(rod.precisao)} · {NIVEIS[rod.nivel].nome}</span>"
        )
        dica.style.left = f"{min(x(i) / largura * r.width, r.width - 160)}px"

    def sair(ev) -> None:
        guia.setAttribute("visibility", "hidden")
        dica.hidden = True

    alvo = svg.querySelector(".g-alvo")
    for evento, fn in (("pointermove", mover), ("pointerleave", sair)):
        p = create_proxy(fn)
        _proxies.append(p)
        alvo.addEventListener(evento, p)
