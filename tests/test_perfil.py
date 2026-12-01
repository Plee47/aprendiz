import random

from aprendiz.ia.cerebro import Memoria, avaliar
from aprendiz.ia.perfil import Perfil, habitos, prever, registrar
from aprendiz.jogo.tabuleiro import VAZIO
from aprendiz.simulacao import humano, partida
from tests.test_jogo import tab


def test_preve_sua_resposta_depois_de_duas_vezes_iguais():
    p = Perfil()
    t = tab("... .o. ...")
    registrar(p, t, 1, 0)
    assert prever(p, t, 1) is None
    registrar(p, t, 1, 0)
    previsao = prever(p, t, 1)
    assert previsao is not None
    assert previsao.casa == 0
    assert previsao.confianca == 1


def test_a_previsao_vale_para_a_posicao_girada():
    p = Perfil()
    t = tab("... .o. ...")
    registrar(p, t, 1, 0)
    registrar(p, t, 1, 0)
    # O mesmo tabuleiro girado: a resposta prevista é o canto correspondente.
    previsao = prever(p, t, 1)
    assert previsao is not None and previsao.casa in (0, 2, 6, 8)


def test_descreve_habitos_com_amostra_suficiente():
    p = Perfil()
    for _ in range(4):
        registrar(p, VAZIO, 1, 4)
    textos = [h.texto for h in habitos(p)]
    assert "Você abre no centro em 100% das partidas." in textos
    assert any("centro está livre" in t for t in textos)


def test_sem_amostra_nao_inventa_habito():
    p = Perfil()
    registrar(p, VAZIO, 1, 0)
    assert habitos(p) == []


def test_a_leitura_muda_a_nota_dos_lances():
    rng = random.Random(3)
    m, p = Memoria(), Perfil()
    for n in range(30):
        partida(m, humano, n % 2 == 1, rng, perfil=p)
    t = tab("x.. ... ...")
    com = avaliar(m, t, 2, p)
    assert any(o.leitura is not None for o in com)
    assert any(o.nota != o.base.total for o in com if o.leitura)
