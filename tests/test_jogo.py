import pytest

from aprendiz.jogo.perfeito import lances_perfeitos, todas_as_posicoes, valor
from aprendiz.jogo.simetria import SIMETRIAS, ver
from aprendiz.jogo.tabuleiro import VAZIO, jogar, lances_vencedores, resultado, vencedor


def tab(desenho: str) -> tuple[int, ...]:
    """Monta um tabuleiro a partir de um desenho como "xo. .x. ..o"."""
    return tuple({"x": 1, "o": 2, ".": 0}[c] for c in desenho.replace(" ", ""))


class TestRegras:
    def test_acha_a_linha_vencedora(self):
        assert vencedor(tab("xxx oo. ...")) == (1, (0, 1, 2))
        assert vencedor(tab("o.x .ox x.o")) == (2, (0, 4, 8))
        assert vencedor(tab("xo. ... ...")) is None

    def test_distingue_empate_de_partida_em_andamento(self):
        assert resultado(tab("xox xoo oxx")) == 0
        assert resultado(tab("xo. ... ...")) is None

    def test_lista_os_lances_que_fecham_linha(self):
        assert lances_vencedores(tab("xx. oo. ..."), 1) == [2]
        assert lances_vencedores(tab("xx. oo. ..."), 2) == [5]
        assert lances_vencedores(tab("x.. .x. ..."), 1) == [8]

    def test_nao_deixa_jogar_em_casa_ocupada(self):
        with pytest.raises(ValueError):
            jogar(tab("x.. ... ..."), 0, 2)


class TestSimetria:
    def test_sao_oito_transformacoes_diferentes(self):
        assert len(set(SIMETRIAS)) == 8

    def test_tabuleiros_girados_e_espelhados_tem_a_mesma_chave(self):
        base = tab("x.. .o. ...")
        girados = [tab("..x .o. ..."), tab("... .o. ..x"), tab("... .o. x..")]
        for t in girados:
            assert ver(t, 1).chave == ver(base, 1).chave

    def test_a_chave_e_vista_por_quem_joga(self):
        t = tab("x.. ... ...")
        assert "m" in ver(t, 1).chave
        assert "o" in ver(t, 2).chave

    def test_converte_casas_nos_dois_sentidos(self):
        v = ver(tab("..x .o. ..."), 1)
        for casa in range(9):
            assert v.para_real(v.para_canonica(casa)) == casa


class TestJogoPerfeito:
    def test_com_jogo_perfeito_dos_dois_o_jogo_empata(self):
        assert valor(VAZIO, 1) == 0

    def test_prefere_ganhar_ja_a_ganhar_depois(self):
        # O X ganha de qualquer jeito, mas o lance perfeito é fechar a linha agora.
        assert lances_perfeitos(tab("xx. oo. ..."), 1) == [2]

    def test_bloqueia_quando_precisa(self):
        assert lances_perfeitos(tab("x.. oo. x.."), 1) == [5]

    def test_conhece_todas_as_posicoes_do_jogo(self):
        # 765 posições distintas a menos de simetria, das quais 627 ainda têm lance.
        assert len(todas_as_posicoes()) == 627
