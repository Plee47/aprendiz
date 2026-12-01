# Aprendiz

Jogo da velha contra uma IA que começa sem saber nada e aprende jogando contra você.

Em construção. Já existe:

- **Regras, simetrias e um jogador perfeito** (minimax), que mede quanto a IA aprendeu.
- **O cérebro da IA:** aprendizado por reforço (Monte Carlo) com dez conceitos de peso aprendido
  (fechar, bloquear, armar garfo, tomar o centro...) e lembranças por posição.
- **Precisão:** nas posições em que dá para errar, a chance de ela jogar um lance perfeito.
- **Perfil e explicações:** ela estuda seus hábitos e explica cada lance com o que calculou.
- **A página do jogo**, com a interface também em Python, rodando no navegador com Pyodide.
- **Progresso:** níveis da IA, faíscas por vitória, a Oficina (dica, desfazer, amnésia, espelho e
  lente) e a curva de evolução. Tudo salvo no navegador.
- **Efeitos e temas:** partículas nas jogadas e vitórias, confete, faíscas que voam até o
  contador, quatro temas e a subida de nível animada.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"   # no Windows: .venv\Scripts\pip
pytest
python scripts/calibrar.py          # curva de aprendizado contra um jogador simulado
python scripts/servir.py            # joga em http://localhost:8000
```
