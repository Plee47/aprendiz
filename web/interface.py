"""A interface do jogo, em Python, rodando no navegador com Pyodide.

Este módulo só cuida da página: desenha o tabuleiro, mostra o que a IA pensa e chama o pacote
`aprendiz`, que é quem joga e aprende.
"""

import asyncio

from js import document, window
from pyodide.ffi import create_proxy

from aprendiz.ia.cerebro import (
    Lance,
    Memoria,
    Opcao,
    aprender,
    escolher,
    posicoes_conhecidas,
    precisao,
    temperatura,
)
from aprendiz.ia.conceitos import CONCEITOS, DESCRICAO
from aprendiz.ia.explicacao import (
    Pensamento,
    explicar_aprendizado,
    explicar_lance,
    numero,
    porcento,
)
from aprendiz.ia.perfil import Perfil, habitos, posicoes_observadas, prever, registrar
from aprendiz.jogo.tabuleiro import (
    VAZIO,
    Jogador,
    jogar,
    nome_da_casa,
    outro,
    resultado,
    vencedor,
)

VOCE: Jogador = 1
IA: Jogador = 2

X_SVG = '<path d="M24 24 L76 76"/><path d="M76 24 L24 76"/>'
O_SVG = '<circle cx="50" cy="50" r="29"/>'

_proxies = []


def por_id(i: str):
    return document.getElementById(i)


def ao(el, evento: str, fn) -> None:
    """Liga um evento do navegador a uma função Python."""
    p = create_proxy(fn)
    _proxies.append(p)
    el.addEventListener(evento, p)


def movimento_reduzido() -> bool:
    return bool(window.matchMedia("(prefers-reduced-motion: reduce)").matches)


async def espera(ms: int) -> None:
    await asyncio.sleep((min(ms, 120) if movimento_reduzido() else ms) / 1000)


def tarefa(coro) -> None:
    asyncio.ensure_future(coro)


def cor(nome: str) -> str:
    return window.getComputedStyle(document.documentElement).getPropertyValue(nome).strip()


def cor_de(j: Jogador) -> str:
    return cor("--voce" if j == VOCE else "--ia")


def centro(el) -> tuple[float, float]:
    r = el.getBoundingClientRect()
    return r.left + r.width / 2, r.top + r.height / 2


class Jogo:
    def __init__(self) -> None:
        self.memoria = Memoria()
        self.perfil = Perfil()
        self.rodadas: list[str] = []
        self.precisao = precisao(self.memoria)
        self.tab = VAZIO
        self.vez: Jogador = VOCE
        self.lances: list[Lance] = []
        self.fim: int | None = None
        self.ocupado = False
        self.turno_calor = 0
        self.casas = []
        self.lista = por_id("pensamentos")
        self._montar_tabuleiro()
        self._ligar_abas()
        ao(por_id("proxima"), "click", lambda ev: self.nova_rodada())

    # ---------------- tabuleiro ----------------

    def _montar_tabuleiro(self) -> None:
        caixa = por_id("tabuleiro")
        for i in range(9):
            b = document.createElement("button")
            b.type = "button"
            b.className = "casa"
            b.innerHTML = (
                '<div class="calor"></div><div class="previsao"><span>ela espera aqui</span></div>'
                '<span class="prob"></span><svg class="peca x fantasma" viewBox="0 0 100 100" '
                f'aria-hidden="true">{X_SVG}</svg>'
            )
            ao(b, "click", lambda ev, i=i: self.jogada_voce(i))
            self.casas.append(b)
            caixa.append(b)

    def _rotulo(self, i: int) -> str:
        p = self.tab[i]
        estado = "seu X" if p == VOCE else "O da IA" if p == IA else "vazia"
        return f"{nome_da_casa(i)}, {estado}"

    def desenhar_casas(self, animar: int | None = None) -> None:
        for i, b in enumerate(self.casas):
            velha = b.querySelector(".peca:not(.fantasma)")
            if velha:
                velha.remove()
            p = self.tab[i]
            if p:
                classe = "peca " + ("x" if p == VOCE else "o")
                if i != animar:
                    classe += " sem-animacao"
                desenho = X_SVG if p == VOCE else O_SVG
                b.insertAdjacentHTML(
                    "beforeend",
                    f'<svg class="{classe}" viewBox="0 0 100 100" aria-hidden="true">'
                    f"{desenho}</svg>",
                )
            b.setAttribute("aria-label", self._rotulo(i))
        self.habilitar_casas()

    def habilitar_casas(self) -> None:
        """Só as casas livres, na sua vez, com a partida em andamento, aceitam clique."""
        for i, b in enumerate(self.casas):
            b.disabled = bool(
                self.tab[i] or self.fim is not None or self.vez != VOCE or self.ocupado
            )

    def limpar_marcas(self, *classes: str) -> None:
        for b in self.casas:
            b.classList.remove(*classes)

    def limpar_calor(self) -> None:
        self.limpar_marcas("com-calor", "escolhida")
        for b in self.casas:
            b.querySelector(".calor").style.opacity = "0"

    async def mostrar_calor(self, opcoes: list[Opcao]) -> None:
        self.turno_calor += 1
        turno = self.turno_calor
        maximo = max(o.prob for o in opcoes)
        for o in sorted(opcoes, key=lambda o: o.casa):
            if turno != self.turno_calor:
                return
            calor = self.casas[o.casa].querySelector(".calor")
            calor.style.opacity = str(0.08 + 0.72 * o.prob / maximo)
            await espera(45)

    def desenhar_linha_vitoria(self, linha: tuple[int, int, int], j: Jogador) -> None:
        svg = por_id("linha-vitoria")
        caixa = svg.getBoundingClientRect()
        svg.setAttribute("viewBox", f"0 0 {caixa.width} {caixa.height}")
        ax, ay = centro(self.casas[linha[0]])
        cx, cy = centro(self.casas[linha[2]])
        ext = 0.18
        x1 = ax - (cx - ax) * ext - caixa.left
        y1 = ay - (cy - ay) * ext - caixa.top
        x2 = cx + (cx - ax) * ext - caixa.left
        y2 = cy + (cy - ay) * ext - caixa.top
        comprimento = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        svg.innerHTML = (
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{cor_de(j)}" '
            f'stroke-dasharray="{comprimento}" stroke-dashoffset="{comprimento}" />'
        )
        for i in linha:
            self.casas[i].classList.add("vencedora")
            self.casas[i].style.color = cor_de(j)

    # ---------------- pensamentos ----------------

    def _adicionar(self, li) -> None:
        """Os pensamentos correm de cima para baixo; o mais novo fica embaixo."""
        self.lista.append(li)
        while self.lista.children.length > 60:
            self.lista.firstElementChild.remove()
        self.lista.scrollTop = self.lista.scrollHeight

    def pensar(self, p: Pensamento) -> None:
        li = document.createElement("li")
        li.className = "pensamento"
        li.dataset.tipo = p.tipo
        li.textContent = p.texto
        self._adicionar(li)

    def titulo(self, texto: str) -> None:
        li = document.createElement("li")
        li.className = "pensamento titulo"
        li.textContent = texto
        self._adicionar(li)

    def estado(self, texto: str, pensando: bool = False) -> None:
        e = por_id("estado")
        e.textContent = texto
        e.toggleAttribute("data-pensando", pensando)

    def atualizar_vez(self) -> None:
        v = por_id("vez")
        if self.fim is not None:
            v.textContent = ""
            v.removeAttribute("data-de")
            return
        v.textContent = "sua vez · você é o X" if self.vez == VOCE else "vez dela"
        v.dataset.de = "voce" if self.vez == VOCE else "ia"

    # ---------------- partida ----------------

    def nova_rodada(self) -> None:
        n = len(self.rodadas)
        self.tab = VAZIO
        self.lances = []
        self.fim = None
        self.ocupado = False
        self.vez = VOCE if n % 2 == 0 else IA
        self.turno_calor += 1
        por_id("linha-vitoria").innerHTML = ""
        por_id("resultado").hidden = True
        self.limpar_calor()
        self.limpar_marcas("vencedora")
        for b in self.casas:
            b.style.color = ""
        por_id("rodada").textContent = f"Rodada {n + 1}"
        for li in self.lista.children:
            li.classList.add("antigo")
        quem = "você começa" if self.vez == VOCE else "eu começo"
        self.titulo(f"Rodada {n + 1} · {quem}")
        self.desenhar_casas()
        self.atualizar_vez()
        self.atualizar_tudo()
        if self.vez == IA:
            tarefa(self.turno_ia())
        else:
            self.estado("esperando você")

    def jogada_voce(self, casa: int) -> None:
        if self.fim is not None or self.vez != VOCE or self.ocupado or self.tab[casa]:
            return
        esperado = prever(self.perfil, self.tab, VOCE)
        registrar(self.perfil, self.tab, VOCE, casa)
        if esperado and esperado.confianca >= 0.6:
            if esperado.casa == casa:
                vezes = "uma vez" if esperado.vezes == 1 else f"{esperado.vezes} vezes"
                texto = (
                    "Eu esperava esse lance: nesta posição você já tinha jogado no "
                    f"{nome_da_casa(casa)} {vezes}."
                )
            else:
                texto = f"Você me surpreendeu: eu esperava o {nome_da_casa(esperado.casa)}."
            self.pensar(Pensamento("leitura", texto))
        self.colocar(casa, VOCE)

    def colocar(self, casa: int, j: Jogador) -> None:
        self.lances.append(Lance(self.tab, j, casa))
        self.tab = jogar(self.tab, casa, j)
        self.desenhar_casas(casa)
        r = resultado(self.tab)
        if r is not None:
            tarefa(self.terminar(r))
            return
        self.vez = outro(j)
        self.habilitar_casas()
        self.atualizar_vez()
        if self.vez == IA:
            tarefa(self.turno_ia())
        else:
            self.estado("esperando você")

    async def turno_ia(self) -> None:
        self.ocupado = True
        self.habilitar_casas()
        self.estado("pensando…", True)
        await espera(300)
        d = escolher(self.memoria, self.tab, IA, self.perfil)
        await self.mostrar_calor(d.opcoes)
        await espera(650)
        self.casas[d.casa].classList.add("escolhida")
        await espera(220)
        for p in explicar_lance(d, self.memoria):
            self.pensar(p)
        self.ocupado = False
        turno = self.turno_calor
        self.colocar(d.casa, IA)
        await espera(900)
        if turno == self.turno_calor:
            self.limpar_calor()

    async def terminar(self, r: int) -> None:
        self.fim = r
        self.ocupado = True
        self.habilitar_casas()
        self.atualizar_vez()
        self.estado("aprendendo…", True)
        v = vencedor(self.tab)
        if v:
            self.desenhar_linha_vitoria(v[1], v[0])
        await espera(50)

        antes = self.precisao
        aprendizado = aprender(self.memoria, self.lances, r)
        self.precisao = precisao(self.memoria)
        res = "vitoria" if r == VOCE else "empate" if r == 0 else "derrota"
        self.rodadas.append(res)

        titulo = por_id("resultado-titulo")
        textos = {
            "vitoria": ("Você venceu!", "voce"),
            "derrota": ("Ela venceu", "ia"),
            "empate": ("Empate", ""),
        }
        titulo.textContent, titulo.dataset.de = textos[res]
        por_id("resultado").hidden = False

        await espera(500)
        self.titulo("O que eu aprendi")
        for lic in explicar_aprendizado(aprendizado, self.memoria, IA, r, antes, self.precisao):
            self.pensar(lic)
            await espera(140)
        self.atualizar_tudo(aprendizado.novos_conceitos)
        self.estado("rodada encerrada")
        self.ocupado = False
        por_id("proxima").focus()

    # ---------------- topo e abas ----------------

    def atualizar_topo(self) -> None:
        por_id("nivel-num").textContent = porcento(self.precisao)
        por_id("nivel-barra").style.width = porcento(self.precisao)

    def desenhar_conceitos(self, novos: list[str] | None = None) -> None:
        novos = novos or []
        m = self.memoria
        curiosidade = porcento(temperatura(m.partidas) / 0.5)
        cartoes = []
        for c in CONCEITOS:
            w = max(-1.0, min(1.0, m.w[c]))
            quando = m.descobertas.get(c)
            classes = "conceito"
            if quando is None:
                classes += " trancado"
            if c in novos:
                classes += " novo"
            esquerda = 50 if w >= 0 else 50 + w * 50
            if quando is None:
                rodape = "Ainda não aprendeu"
            else:
                juizo = "bom para ela" if m.w[c] >= 0 else "ela evita"
                rodape = f"Aprendido na partida {quando} · {juizo}"
            frase = DESCRICAO[c].frase
            cartoes.append(
                f'<div class="{classes}">'
                f'<div class="conceito-topo">{DESCRICAO[c].nome}<span>{numero(m.w[c])}</span></div>'
                f"<p>{frase[0].upper() + frase[1:]}</p>"
                f'<div class="barra" role="img" aria-label="peso {numero(m.w[c])}">'
                f'<i class="{"pos" if w >= 0 else "neg"}" '
                f'style="left:{esquerda}%;width:{abs(w) * 50}%"></i></div>'
                f"<small>{rodape}</small></div>"
            )
        por_id("aba-conceitos").innerHTML = (
            '<div class="numeros">'
            f"<div><b>{len(m.descobertas)} de {len(CONCEITOS)}</b>"
            "<span>conceitos aprendidos</span></div>"
            f"<div><b>{posicoes_conhecidas(m)}</b><span>posições lembradas</span></div>"
            f"<div><b>{curiosidade}</b><span>curiosidade</span></div>"
            f'</div><div class="conceitos">{"".join(cartoes)}</div>'
        )

    def desenhar_voce(self) -> None:
        h = habitos(self.perfil)
        obs = posicoes_observadas(self.perfil)
        if h:
            topo = '<ul class="habitos">' + "".join(f"<li>{x.texto}</li>" for x in h) + "</ul>"
        else:
            topo = (
                '<p class="vazio">Jogue algumas rodadas: depois de três partidas ela começa a '
                "perceber os seus hábitos.</p>"
            )
        posicoes = "posição diferente" if obs == 1 else "posições diferentes"
        por_id("aba-voce").innerHTML = topo + (
            f'<p class="vazio">Ela já te viu jogar em {obs} {posicoes}. Quando você repete um '
            "lance numa posição, ela passa a contar com ele.</p>"
        )

    def atualizar_tudo(self, novos: list[str] | None = None) -> None:
        self.atualizar_topo()
        self.desenhar_conceitos(novos)
        self.desenhar_voce()

    def _ligar_abas(self) -> None:
        botoes = list(document.querySelectorAll("[data-aba]"))

        def abrir(nome: str) -> None:
            for b in botoes:
                ativa = b.dataset.aba == nome
                b.setAttribute("aria-selected", "true" if ativa else "false")
                por_id(f"aba-{b.dataset.aba}").hidden = not ativa

        for b in botoes:
            ao(b, "click", lambda ev, nome=b.dataset.aba: abrir(nome))

    def boas_vindas(self) -> None:
        self.pensar(
            Pensamento(
                "curiosa",
                "Oi. Eu ainda não sei jogar, nem sei que três em linha vence. "
                "Vou aprender jogando contra você.",
            )
        )


def iniciar() -> None:
    jogo = Jogo()
    jogo.boas_vindas()
    jogo.nova_rodada()
