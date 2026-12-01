"""A interface do jogo, em Python, rodando no navegador com Pyodide.

Este módulo só cuida da página: desenha o tabuleiro, mostra o que a IA pensa, guarda o progresso
e chama o pacote `aprendiz`, que é quem joga e aprende.
"""

import asyncio
import contextlib
import copy

from grafico import desenhar_evolucao
from js import Object, document, localStorage, window
from pyodide.ffi import create_proxy, to_js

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
from aprendiz.ia.perfil import habitos, posicoes_observadas, prever, registrar
from aprendiz.jogo.perfeito import lances_perfeitos
from aprendiz.jogo.tabuleiro import (
    VAZIO,
    Jogador,
    jogar,
    nome_da_casa,
    outro,
    resultado,
    vencedor,
)
from aprendiz.progresso import (
    CONSUMIVEIS,
    NIVEIS,
    PERMANENTES,
    Item,
    Rodada,
    Salvo,
    comprar,
    de_json,
    nivel_de,
    recompensa,
)

VOCE: Jogador = 1
IA: Jogador = 2
CHAVE = "aprendiz:v1"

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


def objeto(**campos):
    """Um objeto JavaScript, para as funções do navegador que recebem opções."""
    return to_js(campos, dict_converter=Object.fromEntries)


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


def carregar() -> Salvo:
    try:
        return de_json(localStorage.getItem(CHAVE))
    except Exception:
        return Salvo()


def salvar(s: Salvo) -> None:
    # Sem armazenamento (aba anônima, cota cheia), o jogo segue e só não lembra depois.
    with contextlib.suppress(Exception):
        localStorage.setItem(CHAVE, s.para_json())


def efeito(nome: str, *args) -> None:
    """Dispara um efeito de partículas de web/efeitos.js."""
    getattr(window.efeitos, nome)(*(to_js(a) if isinstance(a, list) else a for a in args))


def aplicar_tema(tema: str) -> None:
    document.documentElement.dataset.tema = tema
    meta = document.querySelector('meta[name="theme-color"]')
    if meta:
        meta.setAttribute("content", cor("--fundo"))


def reiniciar_pulso(el, classe: str) -> None:
    """Tira e põe uma classe de animação para ela tocar de novo."""
    el.classList.remove(classe)
    _ = el.offsetWidth
    el.classList.add(classe)


class Jogo:
    def __init__(self) -> None:
        self.salvo = carregar()
        self.precisao_inicial = precisao(Memoria())
        self.precisao = precisao(self.salvo.memoria)
        self.tab = VAZIO
        self.vez: Jogador = VOCE
        self.lances: list[Lance] = []
        self.fim: int | None = None
        self.ocupado = False
        self.pilha: list[tuple] = []
        self.turno_calor = 0
        self.casas = []
        self.lista = por_id("pensamentos")
        self._montar_tabuleiro()
        self._ligar_abas()
        self._ligar_ferramentas()
        self._ligar_oficina()
        ao(por_id("proxima"), "click", lambda ev: self.nova_rodada())
        ao(por_id("apagar"), "click", lambda ev: self.apagar())
        subida = por_id("subida")
        self._fechar_subida = create_proxy(lambda *a: setattr(subida, "hidden", True))
        _proxies.append(self._fechar_subida)
        subida.addEventListener("click", self._fechar_subida)

    @property
    def progresso(self):
        return self.salvo.progresso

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
        # O calor da jogada anterior pode não ter apagado ainda, se você respondeu rápido.
        self.limpar_calor()
        for b in self.casas:
            b.querySelector(".prob").innerHTML = ""
        self.turno_calor += 1
        turno = self.turno_calor
        maximo = max(o.prob for o in opcoes)
        lente = self.progresso.tem("lente")
        for o in sorted(opcoes, key=lambda o: o.casa):
            if turno != self.turno_calor:
                return
            b = self.casas[o.casa]
            b.querySelector(".calor").style.opacity = str(0.08 + 0.72 * o.prob / maximo)
            b.querySelector(".prob").innerHTML = (
                f"{porcento(o.prob)}<small>valor {numero(o.nota)}</small>" if lente else ""
            )
            b.classList.toggle("com-calor", lente)
            await espera(45)

    def mostrar_previsao(self) -> None:
        """Com o Espelho, mostra onde a IA acha que você vai jogar."""
        self.limpar_marcas("prevista")
        if not self.progresso.tem("espelho") or self.vez != VOCE or self.fim is not None:
            return
        p = prever(self.salvo.perfil, self.tab, VOCE)
        if p:
            self.casas[p.casa].classList.add("prevista")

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
        n = len(self.progresso.rodadas)
        self.tab = VAZIO
        self.lances = []
        self.fim = None
        self.ocupado = False
        self.pilha = []
        self.vez = VOCE if n % 2 == 0 else IA
        self.turno_calor += 1
        por_id("linha-vitoria").innerHTML = ""
        por_id("resultado").hidden = True
        self.limpar_calor()
        self.limpar_marcas("vencedora", "dica", "prevista")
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
            self.mostrar_previsao()

    def jogada_voce(self, casa: int) -> None:
        if self.fim is not None or self.vez != VOCE or self.ocupado or self.tab[casa]:
            return
        perfil = self.salvo.perfil
        esperado = prever(perfil, self.tab, VOCE)
        self.pilha.append((self.tab, list(self.lances), copy.deepcopy(perfil)))
        registrar(perfil, self.tab, VOCE, casa)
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
        self.limpar_marcas("dica", "prevista")
        self.desenhar_casas(casa)
        x, y = centro(self.casas[casa])
        efeito("explosao", x, y, [cor_de(j)], 14, 3.5)
        if j == VOCE and self.progresso.tem("cometa"):
            efeito("cometa", x - 140, y - 180, x, y, cor_de(j))
        r = resultado(self.tab)
        if r is not None:
            tarefa(self.terminar(r))
            return
        self.vez = outro(j)
        self.habilitar_casas()
        self.atualizar_vez()
        self.atualizar_ferramentas()
        if self.vez == IA:
            tarefa(self.turno_ia())
        else:
            self.estado("esperando você")
            self.mostrar_previsao()

    async def turno_ia(self) -> None:
        self.ocupado = True
        self.habilitar_casas()
        self.estado("pensando…", True)
        self.atualizar_ferramentas()
        await espera(300)
        d = escolher(self.salvo.memoria, self.tab, IA, self.salvo.perfil)
        await self.mostrar_calor(d.opcoes)
        await espera(650)
        self.casas[d.casa].classList.add("escolhida")
        await espera(220)
        for p in explicar_lance(d, self.salvo.memoria):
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
        nivel_antes = nivel_de(antes)
        self.salvo.guardar_memoria()
        aprendizado = aprender(self.salvo.memoria, self.lances, r)
        self.precisao = precisao(self.salvo.memoria)
        nivel_depois = nivel_de(self.precisao)
        res = "vitoria" if r == VOCE else "empate" if r == 0 else "derrota"
        ganho = recompensa(res, nivel_antes)
        self.progresso.faiscas += ganho
        self.progresso.rodadas.append(Rodada(res, self.precisao, nivel_depois))
        salvar(self.salvo)

        titulo = por_id("resultado-titulo")
        textos = {
            "vitoria": ("Você venceu!", "voce"),
            "derrota": ("Ela venceu", "ia"),
            "empate": ("Empate", ""),
        }
        titulo.textContent, titulo.dataset.de = textos[res]
        if ganho:
            nome = "faísca" if ganho == 1 else "faíscas"
            contra = (
                f" · vitória contra uma IA {NIVEIS[nivel_antes].nome}"
                if res == "vitoria" and nivel_antes > 0
                else ""
            )
            por_id("resultado-ganho").innerHTML = f"<b>+{ganho}</b> {nome}{contra}"
        else:
            por_id("resultado-ganho").textContent = "Sem faíscas desta vez. Ela aprendeu com você."
        por_id("resultado").hidden = False
        self.comemorar(res, v)
        if ganho:
            tarefa(self.voar_faiscas(ganho))

        await espera(500)
        self.titulo("O que eu aprendi")
        licoes = explicar_aprendizado(aprendizado, self.salvo.memoria, IA, r, antes, self.precisao)
        for lic in licoes:
            self.pensar(lic)
            await espera(140)
        if nivel_depois > nivel_antes:
            self.pensar(
                Pensamento(
                    "conceito",
                    f"Subi de nível: agora sou {NIVEIS[nivel_depois].nome}. "
                    f"{NIVEIS[nivel_depois].frase}",
                )
            )
        self.atualizar_tudo(aprendizado.novos_conceitos, segurar_faiscas=ganho > 0)
        self.estado("rodada encerrada")
        self.ocupado = False
        self.atualizar_ferramentas()
        por_id("proxima").focus()
        if nivel_depois > nivel_antes:
            await espera(1000)
            self.mostrar_subida(nivel_depois)

    def comemorar(self, res: str, v) -> None:
        caixa = por_id("tabuleiro")
        supernova = self.progresso.tem("supernova")
        if res == "vitoria" and v:
            cores = [cor("--voce"), cor("--ouro"), "#ffffff"]
            for i in v[1]:
                x, y = centro(self.casas[i])
                efeito("explosao", x, y, cores, 90 if supernova else 36, 13 if supernova else 8)
            efeito("confete", [*cores, cor("--ia")], 260 if supernova else 120)
        elif res == "derrota" and v:
            if not movimento_reduzido():
                reiniciar_pulso(caixa, "tremer")
            for i in v[1]:
                x, y = centro(self.casas[i])
                efeito("explosao", x, y, [cor("--ia"), "#ffffff"], 28, 6)
        else:
            x, y = centro(caixa)
            efeito("poeira", x, y, cor("--suave"))

    async def voar_faiscas(self, ganho: int) -> None:
        """As faíscas saem do tabuleiro e voam até o contador, que só então sobe."""
        await espera(700)
        x, y = centro(por_id("tabuleiro"))
        ax, ay = centro(por_id("faiscas"))
        efeito("recompensa", x, y, ax, ay, cor("--ouro"), ganho)
        await espera(900)
        self.atualizar_topo()
        reiniciar_pulso(por_id("faiscas"), "pulsa")

    def mostrar_subida(self, nivel: int) -> None:
        por_id("subida-nome").textContent = NIVEIS[nivel].nome
        por_id("subida-frase").textContent = NIVEIS[nivel].frase
        s = por_id("subida")
        s.hidden = False
        x, y = centro(s)
        efeito("explosao", x, y, [cor("--ia"), "#ffffff", cor("--ouro")], 70, 10)
        window.setTimeout(self._fechar_subida, 3400)

    # ---------------- ferramentas ----------------

    def pode_usar(self, id: str) -> bool:
        if self.progresso.itens[id] <= 0 or self.ocupado:
            return False
        if id == "amnesia":
            return self.salvo.memoria_anterior is not None
        if self.fim is not None or self.vez != VOCE:
            return False
        return id == "dica" or bool(self.pilha)

    def atualizar_ferramentas(self) -> None:
        for item in CONSUMIVEIS:
            b = por_id(f"usar-{item.id}")
            n = self.progresso.itens[item.id]
            por_id(f"n-{item.id}").textContent = str(n)
            b.disabled = not self.pode_usar(item.id)
            b.title = item.descricao if n else "Compre na Oficina"

    def _ligar_ferramentas(self) -> None:
        def dica(ev) -> None:
            if not self.pode_usar("dica"):
                return
            self.progresso.itens["dica"] -= 1
            for c in lances_perfeitos(self.tab, VOCE):
                self.casas[c].classList.add("dica")
            self.pensar(
                Pensamento(
                    "duvida",
                    "Você pediu uma dica. Eu não vejo dicas, só aprendo com o que acontece.",
                )
            )
            salvar(self.salvo)
            self.atualizar_ferramentas()

        def desfazer(ev) -> None:
            if not self.pode_usar("desfazer"):
                return
            self.tab, self.lances, self.salvo.perfil = self.pilha.pop()
            self.progresso.itens["desfazer"] -= 1
            self.turno_calor += 1
            self.limpar_calor()
            self.limpar_marcas("dica")
            self.desenhar_casas()
            self.pensar(Pensamento("duvida", "Você voltou um lance. Vou fingir que não vi."))
            self.mostrar_previsao()
            salvar(self.salvo)
            self.atualizar_ferramentas()

        def amnesia(ev) -> None:
            if not self.pode_usar("amnesia"):
                return
            self.salvo.memoria = self.salvo.memoria_anterior
            self.salvo.memoria_anterior = None
            self.progresso.itens["amnesia"] -= 1
            self.precisao = precisao(self.salvo.memoria)
            self.pensar(Pensamento("aviso", "Ei... esqueci tudo o que aprendi na última partida."))
            x, y = centro(por_id("tabuleiro"))
            efeito("poeira", x, y, cor("--ia"))
            salvar(self.salvo)
            self.atualizar_tudo()

        ao(por_id("usar-dica"), "click", dica)
        ao(por_id("usar-desfazer"), "click", desfazer)
        ao(por_id("usar-amnesia"), "click", amnesia)

    # ---------------- oficina ----------------

    def _botao_item(self, item: Item) -> str:
        p = self.progresso
        consumivel = item.grupo == "poder"
        dono = not consumivel and p.tem(item.id)
        if dono and item.grupo == "tema":
            if p.tema == item.id:
                acao = (
                    '<span class="em-uso">Em uso <button class="botao" data-tema="noite" '
                    'type="button">Tirar</button></span>'
                )
            else:
                acao = f'<button class="botao" data-tema="{item.id}" type="button">Usar</button>'
        elif dono:
            acao = '<button class="botao" type="button" disabled>Ativo</button>'
        else:
            pode = p.faiscas >= item.preco
            acao = (
                f'<button class="botao{" botao-primario" if pode else ""}" '
                f'data-comprar="{item.id}" type="button"{"" if pode else " disabled"}>'
                f'Comprar · <span class="preco">✦ {item.preco}</span></button>'
            )
        extra = f" <small>(você tem {p.itens[item.id]})</small>" if consumivel else ""
        return (
            f'<div class="item{" seu" if dono else ""}"><b>{item.nome}{extra}</b>'
            f"<p>{item.descricao}</p>{acao}</div>"
        )

    def grupos_da_oficina(self) -> list[tuple[str, list[Item]]]:
        return [
            ("Poderes", list(CONSUMIVEIS)),
            ("Ver a mente da IA", [i for i in PERMANENTES if i.grupo == "visao"]),
            ("Temas", [i for i in PERMANENTES if i.grupo == "tema"]),
            ("Efeitos", [i for i in PERMANENTES if i.grupo == "efeito"]),
        ]

    def desenhar_oficina(self) -> None:
        por_id("oficina-faiscas").textContent = str(self.progresso.faiscas)
        por_id("oficina-itens").innerHTML = "".join(
            f'<h3>{nome}</h3><div class="itens">{"".join(map(self._botao_item, itens))}</div>'
            for nome, itens in self.grupos_da_oficina()
        )

    def ao_comprar(self, id: str, botao) -> None:
        aplicar_tema(self.progresso.tema)
        x, y = centro(botao)
        efeito("explosao", x, y, [cor("--ouro"), "#ffffff"], 24, 5)

    def _ligar_oficina(self) -> None:
        oficina = por_id("oficina")

        def clique(ev) -> None:
            alvo = ev.target.closest("button")
            if not alvo:
                return
            # Atributo ausente no dataset vira AttributeError no Pyodide; getAttribute dá None.
            tema = alvo.getAttribute("data-tema")
            if tema:
                self.progresso.tema = tema
                aplicar_tema(self.progresso.tema)
                salvar(self.salvo)
                self.desenhar_oficina()
                return
            id = alvo.getAttribute("data-comprar")
            if id and comprar(self.progresso, id):
                self.ao_comprar(id, alvo)
                salvar(self.salvo)
                self.atualizar_tudo()
                self.mostrar_previsao()
                self.desenhar_oficina()

        def abrir(ev) -> None:
            self.desenhar_oficina()
            oficina.showModal()

        def fora(ev) -> None:
            if ev.target == oficina:
                oficina.close()

        ao(por_id("oficina-itens"), "click", clique)
        ao(por_id("abrir-oficina"), "click", abrir)
        ao(por_id("fechar-oficina"), "click", lambda ev: oficina.close())
        ao(oficina, "click", fora)

    # ---------------- topo e abas ----------------

    def atualizar_topo(self, faiscas: bool = True) -> None:
        n = nivel_de(self.precisao)
        por_id("nivel-nome").textContent = NIVEIS[n].nome
        por_id("nivel-num").textContent = porcento(self.precisao)
        por_id("nivel-barra").style.width = porcento(self.precisao)
        por_id("nivel").setAttribute(
            "aria-label",
            f"IA no nível {NIVEIS[n].nome}, precisão {porcento(self.precisao)}. Ver evolução.",
        )
        if faiscas:
            por_id("faiscas-num").textContent = str(self.progresso.faiscas)

    def desenhar_conceitos(self, novos: list[str] | None = None) -> None:
        novos = novos or []
        m = self.salvo.memoria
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

    def desenhar_evolucao(self) -> None:
        caixa = por_id("aba-evolucao")
        if caixa.hidden:
            return
        r = self.progresso.rodadas

        def conta(x: str) -> int:
            return sum(1 for y in r if y.resultado == x)

        numeros = (
            (len(r), "rodadas"),
            (conta("vitoria"), "vitórias suas"),
            (conta("empate"), "empates"),
            (conta("derrota"), "vitórias dela"),
            (porcento(self.precisao), "precisão da IA"),
        )
        caixa.innerHTML = (
            '<div class="numeros">'
            + "".join(f"<div><b>{n}</b><span>{t}</span></div>" for n, t in numeros)
            + '</div><div class="grafico"></div>'
        )
        desenhar_evolucao(caixa.querySelector(".grafico"), r, self.precisao_inicial)

    def desenhar_voce(self) -> None:
        h = habitos(self.salvo.perfil)
        obs = posicoes_observadas(self.salvo.perfil)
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

    def atualizar_tudo(self, novos: list[str] | None = None, segurar_faiscas: bool = False) -> None:
        """Redesenha tudo. Com `segurar_faiscas`, o contador espera as faíscas chegarem."""
        self.atualizar_topo(faiscas=not segurar_faiscas)
        self.desenhar_conceitos(novos)
        self.desenhar_evolucao()
        self.desenhar_voce()
        self.atualizar_ferramentas()
        if por_id("oficina").open:
            self.desenhar_oficina()

    def _ligar_abas(self) -> None:
        botoes = list(document.querySelectorAll("[data-aba]"))

        def abrir(nome: str) -> None:
            for b in botoes:
                ativa = b.dataset.aba == nome
                b.setAttribute("aria-selected", "true" if ativa else "false")
                por_id(f"aba-{b.dataset.aba}").hidden = not ativa
            if nome == "evolucao":
                self.desenhar_evolucao()

        for b in botoes:
            ao(b, "click", lambda ev, nome=b.dataset.aba: abrir(nome))

        def ver_evolucao(ev) -> None:
            abrir("evolucao")
            por_id("aba-evolucao").scrollIntoView(
                objeto(behavior="auto" if movimento_reduzido() else "smooth", block="center")
            )

        ao(por_id("nivel"), "click", ver_evolucao)

        espera_redesenho = {"id": None}

        def redimensionar(ev) -> None:
            if espera_redesenho["id"] is not None:
                window.clearTimeout(espera_redesenho["id"])
            espera_redesenho["id"] = window.setTimeout(redesenhar, 150)

        redesenhar = create_proxy(lambda: self.desenhar_evolucao())
        _proxies.append(redesenhar)
        ao(window, "resize", redimensionar)

    # ---------------- recomeçar ----------------

    def apagar(self) -> None:
        if not window.confirm(
            "Apagar tudo? A IA esquece o que aprendeu e suas faíscas e upgrades voltam ao início."
        ):
            return
        with contextlib.suppress(Exception):
            localStorage.removeItem(CHAVE)
        self.salvo = Salvo()
        self.precisao = precisao(self.salvo.memoria)
        aplicar_tema("noite")
        self.lista.replaceChildren()
        self.boas_vindas()
        self.nova_rodada()

    def boas_vindas(self) -> None:
        n = len(self.progresso.rodadas)
        if n:
            conceitos = len(self.salvo.memoria.descobertas)
            self.pensar(
                Pensamento(
                    "lembranca",
                    f"Voltei. Lembro das nossas {n} rodadas e de {conceitos} conceitos que "
                    "aprendi.",
                )
            )
            return
        self.pensar(
            Pensamento(
                "curiosa",
                "Oi. Eu ainda não sei jogar, nem sei que três em linha vence. Vou aprender "
                "jogando contra você. Cada vitória sua vale faíscas para a Oficina.",
            )
        )


def iniciar() -> None:
    jogo = Jogo()
    aplicar_tema(jogo.progresso.tema)
    jogo.boas_vindas()
    jogo.nova_rodada()
