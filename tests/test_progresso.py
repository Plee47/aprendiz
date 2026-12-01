import random

from aprendiz.ia.cerebro import precisao
from aprendiz.progresso import (
    NIVEIS,
    Progresso,
    Rodada,
    Salvo,
    comprar,
    de_json,
    nivel_de,
    recompensa,
)
from aprendiz.simulacao import humano, partida


def test_vencer_uma_ia_mais_forte_paga_mais():
    assert recompensa("vitoria", 0) == 2
    assert recompensa("vitoria", 3) == 5
    assert recompensa("empate", 0) == 1
    assert recompensa("empate", 2) == 2
    assert recompensa("derrota", 4) == 0


def test_compra_so_com_faiscas_e_upgrade_uma_vez():
    p = Progresso(faiscas=10)
    assert comprar(p, "espelho")
    assert p.faiscas == 4
    assert not comprar(p, "espelho")
    assert not comprar(p, "amnesia")  # custa 5, sobraram 4
    assert comprar(p, "dica") and comprar(p, "dica")
    assert p.itens["dica"] == 2
    assert p.faiscas == 0
    assert not comprar(p, "nao-existe")


def test_os_niveis_seguem_a_precisao():
    assert nivel_de(0.4) == 0
    assert NIVEIS[nivel_de(0.56)].nome == "Curiosa"
    assert NIVEIS[nivel_de(0.99)].nome == "Mestre"


def test_salva_e_le_o_jogo_inteiro():
    s = Salvo()
    rng = random.Random(1)
    for n in range(8):
        s.guardar_memoria()
        partida(s.memoria, humano, n % 2 == 1, rng, perfil=s.perfil)
    s.progresso.rodadas.append(Rodada("vitoria", 0.61, 1))
    comprar(s.progresso, "dica")

    lido = de_json(s.para_json())
    assert lido.memoria == s.memoria
    assert lido.memoria_anterior == s.memoria_anterior
    assert lido.perfil == s.perfil
    assert lido.progresso == s.progresso
    assert precisao(lido.memoria) == precisao(s.memoria)


def test_jogo_salvo_estragado_comeca_do_zero():
    for texto in (None, "", "{", '{"versao": 99}', '{"versao": 1, "memoria": 3}'):
        assert de_json(texto) == Salvo()


def test_tema_comprado_ja_entra_em_uso_e_fica_salvo():
    s = Salvo()
    s.progresso.faiscas = 5
    assert comprar(s.progresso, "papel")
    assert s.progresso.tema == "papel"
    assert de_json(s.para_json()).progresso.tema == "papel"
