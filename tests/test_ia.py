import random

from aprendiz.ia.cerebro import Lance, Memoria, aprender, avaliar, precisao, valor_do_lance
from aprendiz.ia.conceitos import presentes, tracos
from aprendiz.jogo.tabuleiro import jogar
from aprendiz.simulacao import humano, partida
from tests.test_jogo import tab


class TestConceitos:
    def test_percebe_fechar_e_bloquear(self):
        t = tab("xx. oo. ...")
        assert "fechar" in presentes(tracos(t, 1, 2))
        assert "bloquear" in presentes(tracos(t, 1, 5))

    def test_percebe_quando_um_lance_ignora_uma_ameaca(self):
        t = tab("x.. oo. x..")
        assert "ignorar" in presentes(tracos(t, 1, 2))
        assert "ignorar" not in presentes(tracos(t, 1, 5))

    def test_percebe_um_garfo(self):
        # X em dois cantos e o terceiro canto abre duas linhas ao mesmo tempo.
        t = tab("x.. .o. ..x")
        assert "garfo" in presentes(tracos(t, 1, 2))
        assert "garfo" not in presentes(tracos(t, 1, 1))

    def test_percebe_o_lugar_do_garfo_do_rival(self):
        t = tab("o.. .x. ..o")
        assert "antigarfo" in presentes(tracos(t, 1, 2))


class TestCerebro:
    def test_sem_experiencia_joga_ao_acaso(self):
        opcoes = avaliar(Memoria(), tab("x.. ... ..."), 2)
        assert all(abs(o.prob - 1 / 8) < 1e-9 for o in opcoes)

    def test_depois_de_perder_o_lance_que_deixou_a_linha_aberta_vale_menos(self):
        m = Memoria()
        t0 = tab("xx. oo. ...")
        # A bola não fechou a linha dela nem bloqueou: jogou no canto de baixo.
        t1 = jogar(t0, 8, 2)
        partida_jogada = [Lance(t0, 2, 8), Lance(t1, 1, 2)]
        antes = valor_do_lance(m, t0, 2, 8).total
        aprender(m, partida_jogada, 1)
        assert valor_do_lance(m, t0, 2, 8).total < antes
        assert m.w["ignorar"] < 0
        assert m.w["fechar"] > 0

    def test_aprende_jogando_perde_menos_e_acerta_mais(self):
        rng = random.Random(7)
        m = Memoria()
        comeco = precisao(m)
        perdas = [partida(m, humano, n % 2 == 1, rng) == "perdeu" for n in range(60)]
        assert sum(perdas[-20:]) < sum(perdas[:20])
        assert precisao(m) > comeco + 0.2
        assert m.descobertas["fechar"] <= 15
