from aprendiz.ia.cerebro import Lance, Memoria, aprender, escolher
from aprendiz.ia.explicacao import explicar_aprendizado, explicar_lance, numero, porcento
from aprendiz.jogo.tabuleiro import jogar
from tests.test_jogo import tab


def test_formata_numeros_em_portugues():
    assert numero(0.624) == "+0,62"
    assert numero(-0.3) == "−0,30"
    assert numero(-0.001) == "0,00"
    assert porcento(0.555) == "56%"


def test_sem_experiencia_ela_diz_que_nao_sabe_nada():
    d = escolher(Memoria(), tab("x.. ... ..."), 2, aleatorio=lambda: 0.5)
    [p] = explicar_lance(d, Memoria())
    assert p.tipo == "curiosa"
    assert "não sei nada" in p.texto


def test_explica_o_lance_pelo_conceito_que_aprendeu():
    m = Memoria()
    m.w["bloquear"] = 0.8
    m.descobertas["bloquear"] = 3
    m.partidas = 40  # firme, sem curiosidade
    t = tab("xx. .o. ...")
    d = escolher(m, t, 2, aleatorio=lambda: 0.5)
    assert d.casa == 2
    [p, *_] = explicar_lance(d, m)
    assert p.tipo == "conceito"
    assert p.texto == (
        "Joguei no canto de cima à direita para bloquear uma linha sua. "
        "Aprendi isso na partida 3, e hoje vale +0,80 para mim."
    )


def test_depois_de_perder_conta_o_erro_e_os_conceitos_novos():
    m = Memoria()
    t0 = tab("xx. oo. ...")
    t1 = jogar(t0, 8, 2)
    a = aprender(m, [Lance(t0, 2, 8), Lance(t1, 1, 2)], 1)
    licoes = explicar_aprendizado(a, m, 2, 1, 0.4, 0.45)
    tipos = [lic.tipo for lic in licoes]
    assert tipos[:2] == ["erro", "copia"]
    assert "Meu erro: joguei no canto de baixo à direita" in licoes[0].texto
    assert licoes[-1].texto == "Minha precisão subiu de 40% para 45%."
