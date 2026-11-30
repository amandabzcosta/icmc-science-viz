import argparse
import base64
import io
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
import websocket
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gerar_figuras import RAIZ, com_rotulo, grade, navegador
from dados import MATRIZ, NOMES_TEMAS
from simular_daltonismo import MATRIZES, simular

PASTA = RAIZ / "report/entrega2/prints"
URL_APP = "http://127.0.0.1:8050/"
LARGURA, ESCALA = 1920, 2
BARRA = [".barra-filtros"]
RESUMO = ["#resumo-recorte", "#limpar-selecao"]

def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

def cartao(id_grafico):
    return f"section.cartao:has(#{id_grafico})"

class Navegador:
    def __init__(self, perfil):
        porta = porta_livre()
        self.processo = subprocess.Popen([navegador(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                                          f"--remote-debugging-port={porta}", f"--user-data-dir={perfil}",
                                          f"--window-size={LARGURA},1080", "about:blank"])
        for _ in range(60):
            try:
                alvo = next(a for a in json.load(urlopen(f"http://127.0.0.1:{porta}/json")) if a["type"] == "page")
                break
            except Exception:
                time.sleep(0.5)
        self.ws = websocket.create_connection(alvo["webSocketDebuggerUrl"], timeout=180)
        self.contador = 0

    def cdp(self, metodo, **params):
        self.contador += 1
        self.ws.send(json.dumps({"id": self.contador, "method": metodo, "params": params}))
        while True:
            resposta = json.loads(self.ws.recv())
            if resposta.get("id") == self.contador:
                return resposta.get("result", {})

    def js(self, codigo):
        resultado = self.cdp("Runtime.evaluate", expression=codigo, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in resultado:
            raise RuntimeError(f"Erro de JavaScript na página: {resultado['exceptionDetails'].get('exception', {}).get('description')}")
        return resultado.get("result", {}).get("value")

    def esperar(self, maximo=60):
        time.sleep(1.2)
        fim = time.time() + maximo
        while time.time() < fim and self.js("document.querySelectorAll('[data-dash-is-loading=\"true\"]').length"):
            time.sleep(0.3)
        time.sleep(1.0)

    def abrir(self, url):
        self.cdp("Page.enable")
        self.cdp("Emulation.setDeviceMetricsOverride", width=LARGURA, height=1080, deviceScaleFactor=ESCALA, mobile=False)
        self.cdp("Page.navigate", url=url)
        time.sleep(3)
        self.esperar()
        altura = int(self.js("document.documentElement.scrollHeight"))
        self.cdp("Emulation.setDeviceMetricsOverride", width=LARGURA, height=altura, deviceScaleFactor=ESCALA, mobile=False)
        self.esperar()

    def recorte(self, seletores):
        caixas = self.js("(" + json.dumps(seletores) + ").map(s => { const r = document.querySelector(s)"
                         ".getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        x0, y0 = min(c[0] for c in caixas), min(c[1] for c in caixas)
        x1, y1 = max(c[2] for c in caixas), max(c[3] for c in caixas)
        dados = self.cdp("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                         clip={"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0, "scale": 1})["data"]
        return Image.open(io.BytesIO(base64.b64decode(dados))).convert("RGB")

    def fechar(self):
        try:
            self.cdp("Browser.close")
        except Exception:
            pass
        self.ws.close()
        try:
            self.processo.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.processo.kill()

def empilhar(imagens, espaco=24):
    largura = max(im.width for im in imagens)
    saida = Image.new("RGB", (largura, sum(im.height for im in imagens) + espaco * (len(imagens) - 1)), "white")
    y = 0
    for im in imagens:
        saida.paste(im, (0, y))
        y += im.height + espaco
    return saida

def marcar(nav, id_controle, valor):
    nav.js(f"document.querySelector('#{id_controle} input[value=\"{valor}\"]').click()")
    nav.esperar()

def clicar(nav, id_elemento):
    nav.js(f"document.querySelector('#{id_elemento}').click()")
    nav.esperar()

TEMA_Q4 = next(nome for nome in NOMES_TEMAS.values() if "Data Visualization" in nome)
PAR_Q6 = MATRIZ[MATRIZ["comunidade_a"] < MATRIZ["comunidade_b"]].nlargest(1, "potencial").iloc[0]
PAR_Q6 = (f"C{int(PAR_Q6['comunidade_a'])}", f"C{int(PAR_Q6['comunidade_b'])}")

def laco_no_tema(nav, nome):
    nav.js(f"""(() => {{
      const gd = document.querySelector('#mapa-grafico .js-plotly-plot'), pontos = [];
      gd.data.forEach((t, c) => {{ if (t.name === {json.dumps(nome)})
        t.customdata.forEach((cd, i) => pontos.push({{curveNumber: c, pointNumber: i, customdata: cd}})); }});
      gd.emit('plotly_selected', {{points: pontos}});
    }})()""")
    nav.esperar()

def clique_na_matriz(nav, linha, coluna):
    nav.js(f"document.querySelector('#matriz-grafico .js-plotly-plot')"
           f".emit('plotly_click', {{points: [{{x: '{coluna}', y: '{linha}'}}]}})")
    nav.esperar()

def limpar(nav):
    clicar(nav, "limpar-selecao")
    clicar(nav, "limpar-filtros")

def salvar(imagem, nome, legenda):
    imagem.save(PASTA / f"{nome}.png", optimize=True)
    print(f"  {nome}.png  ({imagem.width} x {imagem.height})  {legenda}")

def com_barra(nav, *graficos, inteira=False):
    return empilhar([nav.recorte(BARRA if inteira else RESUMO), nav.recorte([cartao(g) for g in graficos])])

def prints(nav):
    salvar(nav.recorte(["main"]), "00_app_inteiro", "as 6 visões e a barra de filtros, sem seleção")

    print("Q4 — temas × comunidades")
    salvar(nav.recorte([cartao("mapa-grafico")]), "q4_1_mapa_temas", "mapa colorido por tema")
    laco_no_tema(nav, TEMA_Q4)
    salvar(com_barra(nav, "mapa-grafico", "rede-grafico", inteira=True), "q4_2_laco_mapa_rede",
           f"laço no tema {TEMA_Q4} → autores destacados na rede, em várias comunidades")
    salvar(com_barra(nav, "matriz-grafico"), "q4_3_matriz_selecao", f"coautoria entre comunidades dentro de {TEMA_Q4}")
    clicar(nav, "limpar-selecao")
    marcar(nav, "mapa-cor", "comunidade")
    salvar(nav.recorte([cartao("mapa-grafico")]), "q4_4_mapa_comunidades", "o mesmo mapa colorido por comunidade")
    marcar(nav, "mapa-cor", "tema")

    print("Q5 — internacionalização")
    marcar(nav, "serie-metrica", "citacoes")
    salvar(nav.recorte([cartao("serie-grafico")]), "q5_1_serie_todas", "citações médias por obra, todas as obras")
    nav.js("document.querySelector('#filtro-internacional input').click()")
    nav.esperar()
    salvar(com_barra(nav, "serie-grafico", inteira=True), "q5_2_serie_internacionais", "a mesma série só com obras internacionais")
    salvar(com_barra(nav, "mapa-grafico", "rede-grafico", inteira=True), "q5_3_filtro_outras_visoes",
           "o mesmo filtro muda o mapa e a rede")
    limpar(nav)
    marcar(nav, "serie-metrica", "obras")

    print("Q6 — colaboração potencial")
    marcar(nav, "matriz-metrica", "potencial")
    salvar(nav.recorte([cartao("matriz-grafico")]), "q6_1_matriz_potencial", "matriz em potencial")
    clique_na_matriz(nav, *PAR_Q6)
    salvar(com_barra(nav, "matriz-grafico"), "q6_2_clique_par", f"clique em {PAR_Q6[0]} × {PAR_Q6[1]} (célula contornada)")
    marcar(nav, "mapa-cor", "comunidade")
    salvar(com_barra(nav, "mapa-grafico"), "q6_3_mapa", f"obras de {PAR_Q6[0]} e {PAR_Q6[1]} destacadas no mapa")
    salvar(com_barra(nav, "rede-grafico", "ranking-grafico"), "q6_4_rede_ranking",
           "os dois grupos na rede e os possíveis intermediários no ranking")
    limpar(nav)
    marcar(nav, "mapa-cor", "tema")
    marcar(nav, "matriz-metrica", "n_obras")

def acessibilidade():
    print("Acessibilidade — simulação de daltonismo das visões novas")
    nomes = {"protanopia": "Protanopia", "deuteranopia": "Deuteranopia", "tritanopia": "Tritanopia"}
    for origem in ["q4_1_mapa_temas", "q4_4_mapa_comunidades", "q6_1_matriz_potencial"]:
        base = Image.open(PASTA / f"{origem}.png").convert("RGB")
        versoes = [com_rotulo(base, "Visão normal")] + [com_rotulo(simular(base, m), nomes[t]) for t, m in MATRIZES.items()]
        salvar(grade(versoes, 2, base.width // 60), f"acessibilidade_{origem.split('_', 2)[2]}_4_visoes",
               "visão normal + protanopia, deuteranopia e tritanopia")

def app_no_ar():
    try:
        return urlopen(URL_APP, timeout=2).status == 200
    except Exception:
        return False

def main():
    argparse.ArgumentParser(description="Prints dos caminhos de exploração da 2ª entrega (Q4–Q6)").parse_args()
    PASTA.mkdir(parents=True, exist_ok=True)
    servidor = None
    if not app_no_ar():
        servidor = subprocess.Popen([sys.executable, str(RAIZ / "app/app.py")], cwd=RAIZ,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            if app_no_ar():
                break
            time.sleep(1)
        else:
            raise SystemExit("O app não respondeu em http://127.0.0.1:8050.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        nav = Navegador(perfil)
        try:
            nav.abrir(URL_APP)
            prints(nav)
        finally:
            nav.fechar()
            if servidor:
                servidor.terminate()
    acessibilidade()
    print(f"\nPrints em {PASTA.relative_to(RAIZ)}")

if __name__ == "__main__":
    main()
