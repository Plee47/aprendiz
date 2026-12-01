// Carrega o Python no navegador (Pyodide), copia o pacote aprendiz para o sistema de arquivos
// dele e entrega o controle para web/interface.py. Todo o jogo roda em Python.

const aviso = document.getElementById("carregando-texto");
const PASTA = "/home/pyodide/aprendiz-web";

async function iniciar() {
  const [pyodide, arquivos] = await Promise.all([
    loadPyodide(),
    fetch("arquivos.json").then((r) => r.json()),
  ]);
  aviso.textContent = "Lembrando do que aprendeu…";
  const textos = await Promise.all(arquivos.map((a) => fetch(a).then((r) => r.text())));
  arquivos.forEach((caminho, i) => {
    const destino = `${PASTA}/${caminho}`;
    pyodide.FS.mkdirTree(destino.slice(0, destino.lastIndexOf("/")));
    pyodide.FS.writeFile(destino, textos[i]);
  });
  await pyodide.runPythonAsync(`
import sys
sys.path.insert(0, "${PASTA}")
import interface
interface.iniciar()
`);
  document.getElementById("carregando").classList.add("pronto");
}

iniciar().catch((erro) => {
  console.error(erro);
  aviso.textContent = "Não consegui acordar a IA. Recarregue a página para tentar de novo.";
});
