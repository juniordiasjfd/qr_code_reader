"""
Leitor de QR Code por captura de tela (Windows).

Uso:
  1. Clique em "Capturar região" (ou Ctrl+N na janela).
  2. Arraste um retângulo sobre o QR code. Esc ou botão direito cancela.
  3. O conteúdo aparece na caixa de texto (e pode ser copiado automaticamente).

Também lê QR de um arquivo de imagem ou de uma imagem na área de transferência
(ex.: depois de um Win+Shift+S).

Os últimos 10 QR codes lidos ficam no histórico (salvo em
%APPDATA%\\qr_leitor\\historico.json). F1 ou o botão "Ajuda" mostram as instruções.

Dependências:  pip install opencv-python pillow numpy
Opcional (melhora a leitura em casos difíceis):  pip install pyzbar
Gerar .exe:  pyinstaller --onefile --noconsole qr_leitor.py
"""

import json
import os
import sys
import webbrowser
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont

import cv2
import numpy as np
from PIL import Image, ImageGrab, ImageTk, ImageEnhance


# ---------------------------------------------------------------------------
# Ajustes específicos do Windows
# ---------------------------------------------------------------------------

def habilitar_dpi_awareness():
    """Sem isso, com escala de 125%/150%, as coordenadas do mouse não batem
    com os pixels da captura e o recorte sai deslocado."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def geometria_tela_virtual():
    """Retorna (x, y, largura, altura) da área que cobre todos os monitores."""
    if sys.platform == "win32":
        import ctypes
        u = ctypes.windll.user32
        return (u.GetSystemMetrics(76), u.GetSystemMetrics(77),
                u.GetSystemMetrics(78), u.GetSystemMetrics(79))
    return None


# ---------------------------------------------------------------------------
# Decodificação
# ---------------------------------------------------------------------------

def _variantes(bgr):
    """Gera versões da imagem que aumentam a chance de leitura."""
    # Borda branca: recortes muito justos perdem a "zona de silêncio" do QR.
    bgr = cv2.copyMakeBorder(bgr, 30, 30, 30, 30,
                             cv2.BORDER_CONSTANT, value=(255, 255, 255))
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    yield bgr
    yield gray
    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    yield otsu
    # QRs pequenos na tela leem melhor ampliados.
    menor_lado = min(gray.shape[:2])
    for fator in (2, 3, 4):
        if menor_lado * fator > 2400:
            break
        yield cv2.resize(gray, None, fx=fator, fy=fator,
                         interpolation=cv2.INTER_NEAREST)
    yield cv2.bitwise_not(gray)  # QR invertido (claro sobre escuro)


def decodificar_qr(img_pil):
    """Retorna lista de textos encontrados (pode haver mais de um QR)."""
    bgr = cv2.cvtColor(np.array(img_pil.convert("RGB")), cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()

    for v in _variantes(bgr):
        try:
            ok, textos, _, _ = detector.detectAndDecodeMulti(v)
        except cv2.error:
            ok, textos = False, []
        if ok:
            textos = [t for t in textos if t]
            if textos:
                return list(dict.fromkeys(textos))  # remove duplicados
        try:
            t, _, _ = detector.detectAndDecode(v)
            if t:
                return [t]
        except cv2.error:
            pass

    # Fallback opcional com zbar
    try:
        from pyzbar.pyzbar import decode, ZBarSymbol
        for v in _variantes(bgr):
            res = decode(v, symbols=[ZBarSymbol.QRCODE])
            if res:
                textos = []
                for r in res:
                    try:
                        textos.append(r.data.decode("utf-8"))
                    except UnicodeDecodeError:
                        textos.append(r.data.decode("latin-1"))
                return list(dict.fromkeys(textos))
    except Exception:
        pass
    return []


# ---------------------------------------------------------------------------
# Sobreposição de seleção (estilo "ferramenta de recorte")
# ---------------------------------------------------------------------------

class SeletorRegiao(tk.Toplevel):
    def __init__(self, master, screenshot, origem, ao_concluir):
        super().__init__(master)
        self.screenshot = screenshot
        self.ao_concluir = ao_concluir
        self.inicio = None
        self.ret = None

        ox, oy = origem
        w, h = screenshot.size
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.geometry(f"{w}x{h}+{ox}+{oy}")
        self.configure(cursor="crosshair")

        escurecida = ImageEnhance.Brightness(screenshot).enhance(0.55)
        self._fundo = ImageTk.PhotoImage(escurecida)
        self._claro = None

        self.canvas = tk.Canvas(self, width=w, height=h,
                                highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, image=self._fundo, anchor="nw")
        self.recorte_img = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.create_text(
            w // 2, 30, fill="white", font=("Segoe UI", 14, "bold"),
            text="Arraste sobre o QR code  •  Esc ou botão direito para cancelar")

        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", lambda e: self._fechar(None))
        self.bind("<Escape>", lambda e: self._fechar(None))

        self.after(50, self._focar)

    def _focar(self):
        self.lift()
        self.focus_force()

    def _press(self, e):
        self.inicio = (e.x, e.y)
        self.ret = self.canvas.create_rectangle(
            e.x, e.y, e.x, e.y, outline="#ff3b30", width=2)

    def _drag(self, e):
        if not self.inicio:
            return
        x0, y0 = self.inicio
        self.canvas.coords(self.ret, x0, y0, e.x, e.y)
        # Mostra a área selecionada sem escurecimento
        l, t = min(x0, e.x), min(y0, e.y)
        r, b = max(x0, e.x), max(y0, e.y)
        if r - l > 2 and b - t > 2:
            self._claro = ImageTk.PhotoImage(self.screenshot.crop((l, t, r, b)))
            self.canvas.itemconfigure(self.recorte_img, image=self._claro)
            self.canvas.coords(self.recorte_img, l, t)
            self.canvas.tag_raise(self.ret)

    def _release(self, e):
        if not self.inicio:
            return
        x0, y0 = self.inicio
        l, t = min(x0, e.x), min(y0, e.y)
        r, b = max(x0, e.x), max(y0, e.y)
        if r - l < 10 or b - t < 10:
            self._fechar(None)
            return
        self._fechar(self.screenshot.crop((l, t, r, b)))

    def _fechar(self, recorte):
        self.destroy()
        self.ao_concluir(recorte)


# ---------------------------------------------------------------------------
# Histórico
# ---------------------------------------------------------------------------

MAX_HISTORICO = 10
ARQUIVO_HISTORICO = os.path.join(
    os.environ.get("APPDATA") or os.path.expanduser("~"),
    "qr_leitor", "historico.json")


def carregar_historico():
    try:
        with open(ARQUIVO_HISTORICO, encoding="utf-8") as f:
            dados = json.load(f)
        return [d for d in dados
                if isinstance(d, dict) and "texto" in d][:MAX_HISTORICO]
    except (OSError, ValueError):
        return []


def salvar_historico(itens):
    try:
        os.makedirs(os.path.dirname(ARQUIVO_HISTORICO), exist_ok=True)
        with open(ARQUIVO_HISTORICO, "w", encoding="utf-8") as f:
            json.dump(itens, f, ensure_ascii=False, indent=1)
    except OSError:
        pass  # histórico é conveniência; não deve travar o app


TEXTO_AJUDA = """\
COMO LER UM QR CODE

📷 Capturar região (Ctrl+N)
   A janela some e a tela fica escurecida. Arraste um retângulo
   sobre o QR code. Esc ou botão direito cancela.

Abrir imagem…
   Lê o QR code de um arquivo (PNG, JPG, BMP, GIF, WEBP).

Colar imagem (Ctrl+V)
   Lê o QR code de uma imagem copiada: um print do Win+Shift+S,
   "Copiar imagem" no navegador ou um arquivo copiado no Explorer.

RESULTADO

• O conteúdo aparece na caixa de texto. Com "Copiar
  automaticamente" marcado, ele já vai para a área de transferência.
• "Abrir link" abre no navegador o primeiro endereço http(s) lido.
• Se nada for encontrado, tente selecionar uma área um pouco
  maior, com margem branca em volta do QR code.

HISTÓRICO

Os últimos 10 QR codes lidos ficam listados embaixo, inclusive
depois de fechar o programa. "Copiar" copia aquele item; um
duplo clique no texto mostra o item completo na caixa principal.

Atalhos: Ctrl+N capturar • Ctrl+V colar imagem • F1 ajuda"""


# ---------------------------------------------------------------------------
# Janela principal
# ---------------------------------------------------------------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Leitor de QR Code")
        self.geometry("800x600")
        self.minsize(460, 460)
        self.historico = carregar_historico()

        barra = ttk.Frame(self, padding=8)
        barra.pack(fill="x")
        ttk.Button(barra, text="📷  Capturar região",
                   command=self.capturar).pack(side="left")
        ttk.Button(barra, text="Abrir imagem…",
                   command=self.abrir_imagem).pack(side="left", padx=6)
        ttk.Button(barra, text="Colar imagem",
                   command=self.colar_imagem).pack(side="left")
        ttk.Button(barra, text="Ajuda", width=6,
                   command=self.ajuda).pack(side="right")

        opcoes = ttk.Frame(self, padding=(8, 0, 8, 6))
        opcoes.pack(fill="x")
        self.copiar_auto = tk.BooleanVar(value=True)
        ttk.Checkbutton(opcoes, text="Copiar automaticamente",
                        variable=self.copiar_auto).pack(side="left")

        # Empacotados de baixo para cima, para a caixa de texto ocupar o resto.
        caixa_hist = ttk.LabelFrame(self, text=f"Histórico (últimos {MAX_HISTORICO})",
                                    padding=(8, 4))
        caixa_hist.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
        topo_hist = ttk.Frame(caixa_hist)
        topo_hist.pack(fill="x")
        self.hist_vazio = ttk.Label(topo_hist, text="Nenhum QR code lido ainda.",
                                    foreground="#888")
        ttk.Button(topo_hist, text="Limpar histórico",
                   command=self.limpar_historico).pack(side="right")
        self.lista_hist = ttk.Frame(caixa_hist)
        self.lista_hist.pack(fill="x", pady=(4, 0))

        rodape = ttk.Frame(self, padding=8)
        rodape.pack(side="bottom", fill="x")

        self.texto = tk.Text(self, wrap="word", font=("Consolas", 11),
                             padx=8, pady=8, height=6)
        self.texto.pack(fill="both", expand=True, padx=8)

        ttk.Button(rodape, text="Copiar",
                   command=self.copiar).pack(side="left")
        self.btn_link = ttk.Button(rodape, text="Abrir link",
                                   command=self.abrir_link, state="disabled")
        self.btn_link.pack(side="left", padx=6)
        ttk.Button(rodape, text="Limpar",
                   command=lambda: self._mostrar([])).pack(side="left")
        self.status = ttk.Label(rodape, text="Pronto.", foreground="#666")
        self.status.pack(side="right")

        self.bind_all("<Control-n>", lambda e: self.capturar())
        self.bind_all("<Control-v>", self._atalho_colar)
        self.bind_all("<F1>", lambda e: self.ajuda())

        self._desenhar_historico()

    def _atalho_colar(self, _evento):
        # Dentro da caixa de texto, Ctrl+V continua colando texto normalmente.
        if isinstance(self.focus_get(), tk.Text):
            return
        self.colar_imagem()

    def ajuda(self):
        janela = tk.Toplevel(self)
        janela.title("Ajuda — Leitor de QR Code")
        janela.transient(self)
        janela.resizable(False, False)
        ttk.Label(janela, text=TEXTO_AJUDA, justify="left",
                  font=("Segoe UI", 10), padding=16).pack()
        ttk.Button(janela, text="Fechar",
                   command=janela.destroy).pack(pady=(0, 12))
        janela.bind("<Escape>", lambda e: janela.destroy())
        janela.focus_force()

    # --- Fontes de imagem -------------------------------------------------

    def capturar(self):
        self.withdraw()
        # Espera a janela sumir antes de fotografar a tela
        self.after(250, self._tirar_print)

    def _tirar_print(self):
        try:
            geo = geometria_tela_virtual()
            if geo:
                x, y, _, _ = geo
                shot = ImageGrab.grab(all_screens=True)
                origem = (x, y)
            else:
                shot = ImageGrab.grab()
                origem = (0, 0)
        except Exception as exc:
            self.deiconify()
            messagebox.showerror("Erro", f"Falha ao capturar a tela:\n{exc}")
            return
        SeletorRegiao(self, shot, origem, self._apos_selecao)

    def _apos_selecao(self, recorte):
        self.deiconify()
        self.lift()
        self.focus_force()
        if recorte is not None:
            self._processar(recorte)
        else:
            self.status.config(text="Captura cancelada.")

    def abrir_imagem(self):
        caminho = filedialog.askopenfilename(
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                       ("Todos", "*.*")])
        if caminho:
            try:
                self._processar(Image.open(caminho))
            except Exception as exc:
                messagebox.showerror("Erro", f"Não consegui abrir a imagem:\n{exc}")

    def colar_imagem(self):
        conteudo = ImageGrab.grabclipboard()
        if isinstance(conteudo, Image.Image):
            self._processar(conteudo)
        elif isinstance(conteudo, list) and conteudo:  # arquivos copiados
            try:
                self._processar(Image.open(conteudo[0]))
            except Exception:
                self.status.config(text="A área de transferência não tem imagem.")
        else:
            self.status.config(text="A área de transferência não tem imagem.")

    # --- Resultado --------------------------------------------------------

    def _processar(self, img):
        self.status.config(text="Lendo…")
        self.update_idletasks()
        textos = decodificar_qr(img)
        self._mostrar(textos)
        if not textos:
            self.status.config(text="Nenhum QR code encontrado. Tente uma área um pouco maior.")
            return
        self._adicionar_historico(textos)
        n = len(textos)
        self.status.config(text=f"{n} QR code{'s' if n > 1 else ''} lido{'s' if n > 1 else ''}.")
        if self.copiar_auto.get():
            self.copiar()

    # --- Histórico --------------------------------------------------------

    def _adicionar_historico(self, textos):
        agora = datetime.now().strftime("%d/%m %H:%M")
        for t in reversed(textos):  # o primeiro QR lido fica no topo
            # Uma leitura repetida sobe para o topo em vez de duplicar.
            self.historico = [h for h in self.historico if h["texto"] != t]
            self.historico.insert(0, {"texto": t, "quando": agora})
        del self.historico[MAX_HISTORICO:]
        salvar_historico(self.historico)
        self._desenhar_historico()

    def _desenhar_historico(self):
        for w in self.lista_hist.winfo_children():
            w.destroy()
        if not self.historico:
            self.hist_vazio.pack(side="left")
            return
        self.hist_vazio.pack_forget()
        for item in self.historico:
            linha = ttk.Frame(self.lista_hist)
            linha.pack(fill="x", pady=1)
            ttk.Button(linha, text="Copiar", width=7,
                       command=lambda t=item["texto"]: self._copiar_item(t)
                       ).pack(side="right")
            ttk.Label(linha, text=item.get("quando", ""), foreground="#888",
                      width=12).pack(side="left")
            # width=1: o rótulo não "empurra" a janela; ocupa o espaço que sobrar
            # e o texto é cortado conforme a largura real (ver _ajustar_rotulo).
            rotulo = ttk.Label(linha, width=1, cursor="hand2")
            rotulo.texto_completo = " ".join(item["texto"].split())
            rotulo.pack(side="left", fill="x", expand=True)
            rotulo.bind("<Configure>", self._ajustar_rotulo)
            rotulo.bind("<Double-Button-1>",
                        lambda e, t=item["texto"]: self._mostrar([t]))

    @staticmethod
    def _ajustar_rotulo(evento):
        """Corta o texto com "…" para caber na largura atual do rótulo."""
        rotulo = evento.widget
        texto = rotulo.texto_completo
        fonte = tkfont.nametofont("TkDefaultFont")
        largura = evento.width - 4
        if fonte.measure(texto) <= largura:
            rotulo.config(text=texto)
            return
        lo, hi = 0, len(texto)  # maior prefixo que cabe junto com "…"
        while lo < hi:
            meio = (lo + hi + 1) // 2
            if fonte.measure(texto[:meio] + "…") <= largura:
                lo = meio
            else:
                hi = meio - 1
        rotulo.config(text=texto[:lo] + "…")

    def _copiar_item(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)
        resumo = " ".join(texto.split())
        if len(resumo) > 40:
            resumo = resumo[:39] + "…"
        self.status.config(text=f"Copiado: {resumo}")

    def limpar_historico(self):
        if self.historico and messagebox.askyesno(
                "Limpar histórico", "Apagar todos os itens do histórico?"):
            self.historico = []
            salvar_historico(self.historico)
            self._desenhar_historico()

    def _mostrar(self, textos):
        self.texto.delete("1.0", "end")
        self.texto.insert("1.0", "\n\n".join(textos))
        tem_link = any(t.strip().lower().startswith(("http://", "https://"))
                       for t in textos)
        self.btn_link.config(state="normal" if tem_link else "disabled")
        if not textos:
            self.status.config(text="Pronto.")

    def copiar(self):
        conteudo = self.texto.get("1.0", "end").strip()
        if conteudo:
            self.clipboard_clear()
            self.clipboard_append(conteudo)
            self.status.config(text=self.status.cget("text") + "  (copiado)")

    def abrir_link(self):
        for linha in self.texto.get("1.0", "end").split():
            if linha.lower().startswith(("http://", "https://")):
                webbrowser.open(linha)
                break


if __name__ == "__main__":
    habilitar_dpi_awareness()
    App().mainloop()