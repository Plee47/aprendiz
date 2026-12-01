"""Monta o site estático em _site/: a página, o pacote aprendiz e a lista de arquivos Python.

O navegador baixa os arquivos listados em arquivos.json e os entrega ao Pyodide.

    python scripts/montar_site.py
"""

import json
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "_site"


def montar(saida: Path = SAIDA) -> list[str]:
    if saida.exists():
        shutil.rmtree(saida)
    shutil.copytree(RAIZ / "web", saida, ignore=shutil.ignore_patterns("__pycache__"))
    pacote = sorted((RAIZ / "aprendiz").rglob("*.py"))
    arquivos = []
    for arquivo in pacote:
        relativo = arquivo.relative_to(RAIZ).as_posix()
        destino = saida / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(arquivo, destino)
        arquivos.append(relativo)
    arquivos += sorted(p.name for p in (RAIZ / "web").glob("*.py"))
    (saida / "arquivos.json").write_text(json.dumps(arquivos, indent=1), encoding="utf-8")
    return arquivos


if __name__ == "__main__":
    print(f"{len(montar())} arquivos Python em {SAIDA}")
