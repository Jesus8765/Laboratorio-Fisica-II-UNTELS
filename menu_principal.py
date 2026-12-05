# -*- coding: utf-8 -*-
"""
==============================================================================
MENÚ PRINCIPAL · LANZADOR INTEGRADOR DE SIMULACIONES — FÍSICA II
==============================================================================
Instalación (una sola vez):   pip install customtkinter
Ejecución:                    python menu_principal.py      (o: py menu_principal.py)

Coloca ESTE archivo en la misma carpeta que los .py de tus compañeros.
Solo debes rellenar la lista PROYECTOS y las constantes de la cabecera.

LÓGICA DE EJECUCIÓN (sin cambios respecto a la versión anterior):
  1. Verifica que el archivo exista junto a este script.
  2. Si el archivo importa `streamlit`, lo lanza con
        python -m streamlit run <archivo>      (se abre en el navegador)
  3. Si no, lo lanza como proceso independiente:  python <archivo>
==============================================================================
"""

import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

# ----------------------------------------------------------------------------
# 1. DATOS INSTITUCIONALES (edita libremente)
# ----------------------------------------------------------------------------
UNIVERSIDAD = "Universidad Nacional Tecnológica de Lima Sur"
SIGLAS = "UNTELS"
FACULTAD = "Facultad de Ingeniería de Sistemas Computacionales"
CURSO = "Física II (CBR0306)"
CICLO = "Ciclo académico 2026"
DOCENTE = "Dr. José Antonio Manco Chávez"
TITULO_APP = "Laboratorio Virtual de Simulaciones de Física"

# ----------------------------------------------------------------------------
# 2. LISTA DE PROYECTOS  ← RELLENA AQUÍ LOS DATOS DE TUS COMPAÑEROS
#    Obligatorios: "titulo", "autor", "archivo"
#    Opcional    : "descripcion"  (texto breve que aparece en la tarjeta)
#    El tipo (Web/Escritorio/Consola) se detecta solo leyendo el archivo.
# ----------------------------------------------------------------------------
PROYECTOS = [
    {
        "titulo": "Ecuación de continuidad y caudal",
        "autor": "[NOMBRE DEL ESTUDIANTE]",
        "archivo": "simulador_continuidad.py",
        "descripcion": "Conservación de la masa en tuberías de sección variable: "
                       "velocidad, caudal, flujo másico y validación numérica.",
    },
    {
        "titulo": "Elasticidad y Ley de Hooke",
        "autor": "[Compañero 2]",
        "archivo": "hooke.py",
        "descripcion": "Relación esfuerzo–deformación en resortes y materiales.",
    },
    {
        "titulo": "Principio de Bernoulli",
        "autor": "[Compañero 3]",
        "archivo": "bernoulli.py",
        "descripcion": "Presión, velocidad y altura en el flujo de un fluido ideal.",
    },
    {
        "titulo": "Hidrostática",
        "autor": "[Compañero 4]",
        "archivo": "hidrostatica.py",
        "descripcion": "Presión en fluidos en reposo y principio de Arquímedes.",
    },
]

# Si es True, los programas de CONSOLA (que usan input()) se abren en una
# ventana de consola propia en Windows, para poder escribir en ellos.
ABRIR_CONSOLA_NUEVA = True

# ----------------------------------------------------------------------------
# 3. PALETA Y TIPOGRAFÍA (azul marino, gris pizarra, blanco humo, cian y dorado)
# ----------------------------------------------------------------------------
C_FONDO = "#0A1B33"        # azul marino profundo (fondo general)
C_HEADER = "#0E2442"       # cabecera
C_PANEL = "#12294A"        # panel lateral
C_CARD = "#16315A"         # tarjeta
C_CARD_HOVER = "#1C3C6E"   # tarjeta con el mouse encima
C_BORDE = "#27487F"        # bordes suaves
C_TEXTO = "#F4F6F8"        # blanco humo
C_TEXTO_SUAVE = "#9FB3CF"  # gris pizarra claro
C_CIAN = "#22D3EE"         # acento principal
C_CIAN_HOVER = "#67E8F9"
C_ORO = "#D4AF37"          # acento dorado sutil
C_OK = "#34D399"
C_AVISO = "#F59E0B"
C_ERROR = "#F87171"

FUENTE_SERIF = "Georgia"
FUENTE = "Segoe UI"

# Etiquetas (badges): texto, color de fondo, color de texto
BADGES = {
    "web": ("WEB · Streamlit", "#0E7490", "#E0F7FF"),
    "escritorio": ("ESCRITORIO", "#3B4F73", "#EAF0FA"),
    "consola": ("CONSOLA", "#7C5E10", "#FFF4D1"),
    "faltante": ("ARCHIVO NO ENCONTRADO", "#7F1D1D", "#FFE4E4"),
}

CARPETA_BASE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------------------
# 4. LÓGICA DE EJECUCIÓN (la misma de siempre: existe → ¿streamlit? → Popen)
# ----------------------------------------------------------------------------
def leer_codigo(ruta):
    """Devuelve el texto del script (o '' si no se puede leer)."""
    try:
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def usa_streamlit(codigo):
    """True si el script importa streamlit (import streamlit / from streamlit...)."""
    return re.search(r"^\s*(import|from)\s+streamlit\b", codigo, re.MULTILINE) is not None


def es_consola(codigo):
    """Heurística: usa input() y no importa ninguna librería gráfica."""
    graficas = r"^\s*(import|from)\s+(tkinter|customtkinter|pygame|PyQt\d|PySide\d|turtle|matplotlib)"
    return ("input(" in codigo) and not re.search(graficas, codigo, re.MULTILINE)


def detectar_tipo(nombre_archivo):
    """Clasifica el proyecto: 'web', 'escritorio', 'consola' o 'faltante'."""
    ruta = os.path.join(CARPETA_BASE, nombre_archivo)
    if not os.path.isfile(ruta):
        return "faltante"
    codigo = leer_codigo(ruta)
    if usa_streamlit(codigo):
        return "web"
    if es_consola(codigo):
        return "consola"
    return "escritorio"


def ejecutar_proyecto(nombre_archivo):
    """Lanza el proyecto. Devuelve el objeto Popen, o None si hubo un problema."""
    ruta_script = os.path.join(CARPETA_BASE, nombre_archivo)

    # 1) El archivo debe existir en la misma carpeta que este lanzador
    if not os.path.isfile(ruta_script):
        messagebox.showerror(
            "Archivo no encontrado",
            f"No se encontró «{nombre_archivo}» en:\n{CARPETA_BASE}\n\n"
            "Copia el archivo a esta carpeta o corrige el nombre en PROYECTOS.",
        )
        return None

    codigo = leer_codigo(ruta_script)
    try:
        if usa_streamlit(codigo):
            # 2) Streamlit: se abre en el navegador.
            #    (--browser.gatherUsageStats false evita que pida un correo)
            return subprocess.Popen(
                [sys.executable, "-m", "streamlit", "run", ruta_script,
                 "--browser.gatherUsageStats", "false"],
                cwd=CARPETA_BASE,
            )
        # 3) Programa independiente (escritorio o consola)
        flags = 0
        if ABRIR_CONSOLA_NUEVA and sys.platform.startswith("win") and es_consola(codigo):
            flags = subprocess.CREATE_NEW_CONSOLE
        return subprocess.Popen([sys.executable, ruta_script],
                                cwd=CARPETA_BASE, creationflags=flags)
    except Exception as exc:  # noqa: BLE001
        messagebox.showerror("No se pudo ejecutar", f"{nombre_archivo}\n\n{exc}")
        return None


# ----------------------------------------------------------------------------
# 5. INTERFAZ GRÁFICA
# ----------------------------------------------------------------------------
class Tarjeta(ctk.CTkFrame):
    """Tarjeta de un proyecto con hover, badge de tipo y botón de ejecución."""

    def __init__(self, master, indice, proyecto, tipo, al_ejecutar):
        super().__init__(master, fg_color=C_CARD, corner_radius=16,
                         border_width=1, border_color=C_BORDE)
        self.proyecto, self.tipo = proyecto, tipo

        # Franja superior: número de módulo + badge del tipo
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(16, 0))
        ctk.CTkLabel(fila, text=f"MÓDULO {indice:02d}", text_color=C_ORO,
                     font=ctk.CTkFont(FUENTE, 11, "bold")).pack(side="left")
        texto, fondo, color = BADGES[tipo]
        ctk.CTkLabel(fila, text=f"  {texto}  ", fg_color=fondo, text_color=color,
                     corner_radius=10, height=22,
                     font=ctk.CTkFont(FUENTE, 10, "bold")).pack(side="right")

        # Título del tema
        ctk.CTkLabel(self, text=proyecto["titulo"], text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE_SERIF, 18, "bold"),
                     wraplength=270, justify="left", anchor="w"
                     ).pack(fill="x", padx=18, pady=(10, 4))

        # Descripción opcional
        desc = proyecto.get("descripcion", "").strip() or "Simulación interactiva de Física II."
        ctk.CTkLabel(self, text=desc, text_color=C_TEXTO_SUAVE,
                     font=ctk.CTkFont(FUENTE, 12), wraplength=270,
                     justify="left", anchor="nw", height=54
                     ).pack(fill="x", padx=18)

        # Separador fino + autor
        ctk.CTkFrame(self, height=1, fg_color=C_BORDE).pack(fill="x", padx=18, pady=(10, 8))
        ctk.CTkLabel(self, text=f"Autor:  {proyecto['autor']}", text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE, 12), anchor="w"
                     ).pack(fill="x", padx=18)
        ctk.CTkLabel(self, text=proyecto["archivo"], text_color=C_TEXTO_SUAVE,
                     font=ctk.CTkFont("Consolas", 10), anchor="w"
                     ).pack(fill="x", padx=18, pady=(0, 10))

        # Botón principal
        self.boton = ctk.CTkButton(
            self, text="▶  Ejecutar Simulación", height=38, corner_radius=10,
            fg_color=C_CIAN, hover_color=C_CIAN_HOVER, text_color="#06223A",
            font=ctk.CTkFont(FUENTE, 13, "bold"),
            command=lambda: al_ejecutar(proyecto),
        )
        self.boton.pack(fill="x", padx=18, pady=(0, 18))
        if tipo == "faltante":
            self.boton.configure(fg_color="#44526B", hover_color="#55657F",
                                 text_color=C_TEXTO)

        self._enlazar_hover(self)

    # ---- efecto hover: la tarjeta se ilumina al pasar el mouse ----
    def _enlazar_hover(self, widget):
        widget.bind("<Enter>", self._entra, add="+")
        widget.bind("<Leave>", self._sale, add="+")
        for hijo in widget.winfo_children():
            self._enlazar_hover(hijo)

    def _entra(self, _evento=None):
        self.configure(fg_color=C_CARD_HOVER, border_color=C_CIAN)

    def _sale(self, _evento=None):
        # Solo se apaga si el puntero salió realmente de la tarjeta
        x, y = self.winfo_pointerxy()
        x0, y0 = self.winfo_rootx(), self.winfo_rooty()
        if not (x0 <= x < x0 + self.winfo_width() and y0 <= y < y0 + self.winfo_height()):
            self.configure(fg_color=C_CARD, border_color=C_BORDE)


class MenuPrincipal(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title(f"{TITULO_APP} · {SIGLAS}")
        self.geometry("1240x780")
        self.minsize(980, 620)
        self.configure(fg_color=C_FONDO)

        self.procesos = []                 # [(titulo, Popen)] en ejecución
        self.tipos = {p["archivo"]: detectar_tipo(p["archivo"]) for p in PROYECTOS}
        self.var_busqueda = tk.StringVar()
        self.var_filtro = tk.StringVar(value="Todos")
        self.columnas = 0
        self._tarjetas = []
        self._temporizador = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._crear_cabecera()
        self._crear_panel_lateral()
        self._crear_zona_tarjetas()

        self.var_busqueda.trace_add("write", lambda *_: self._reconstruir(forzar=True))
        self.var_filtro.trace_add("write", lambda *_: self._reconstruir(forzar=True))
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._reconstruir(forzar=True)
        self._vigilar_procesos()

    # ---------------- Cabecera institucional ----------------
    def _crear_cabecera(self):
        cab = ctk.CTkFrame(self, fg_color=C_HEADER, corner_radius=0, height=120)
        cab.grid(row=0, column=0, columnspan=2, sticky="ew")
        cab.grid_columnconfigure(1, weight=1)
        ctk.CTkFrame(cab, height=3, fg_color=C_ORO, corner_radius=0
                     ).grid(row=1, column=0, columnspan=3, sticky="ew")

        # "Escudo" simple con las siglas (puedes reemplazarlo por un logo)
        escudo = ctk.CTkFrame(cab, width=72, height=72, corner_radius=36,
                              fg_color=C_PANEL, border_width=2, border_color=C_ORO)
        escudo.grid(row=0, column=0, padx=(28, 18), pady=18)
        escudo.grid_propagate(False)
        ctk.CTkLabel(escudo, text=SIGLAS, text_color=C_ORO,
                     font=ctk.CTkFont(FUENTE_SERIF, 14, "bold")).place(relx=.5, rely=.5, anchor="center")

        bloque = ctk.CTkFrame(cab, fg_color="transparent")
        bloque.grid(row=0, column=1, sticky="w", pady=14)
        ctk.CTkLabel(bloque, text=UNIVERSIDAD.upper(), text_color=C_TEXTO_SUAVE,
                     font=ctk.CTkFont(FUENTE, 12, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(bloque, text=TITULO_APP, text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE_SERIF, 26, "bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(bloque, text=f"{FACULTAD}  ·  {CURSO}  ·  {CICLO}",
                     text_color=C_CIAN, font=ctk.CTkFont(FUENTE, 12), anchor="w").pack(anchor="w")

        ctk.CTkLabel(cab, text=f"Docente\n{DOCENTE}", text_color=C_TEXTO_SUAVE,
                     font=ctk.CTkFont(FUENTE, 12), justify="right"
                     ).grid(row=0, column=2, padx=28, sticky="e")

    # ---------------- Panel lateral: búsqueda, filtro y estado ----------------
    def _crear_panel_lateral(self):
        lado = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=0, width=290)
        lado.grid(row=1, column=0, sticky="ns")
        lado.grid_propagate(False)

        def titulo(txt, top=22):
            ctk.CTkLabel(lado, text=txt, text_color=C_ORO,
                         font=ctk.CTkFont(FUENTE, 11, "bold"), anchor="w"
                         ).pack(fill="x", padx=22, pady=(top, 6))

        titulo("BUSCAR", 24)
        ctk.CTkEntry(lado, textvariable=self.var_busqueda, height=38, corner_radius=10,
                     placeholder_text="🔍  Tema o autor…", fg_color=C_FONDO,
                     border_color=C_BORDE, text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE, 13)).pack(fill="x", padx=22)

        titulo("TIPO DE APLICACIÓN")
        ctk.CTkSegmentedButton(
            lado, values=["Todos", "Web", "Escritorio"], variable=self.var_filtro,
            fg_color=C_FONDO, selected_color=C_CIAN, selected_hover_color=C_CIAN_HOVER,
            unselected_color=C_FONDO, unselected_hover_color=C_CARD_HOVER,
            text_color=C_TEXTO, font=ctk.CTkFont(FUENTE, 12, "bold"),
        ).pack(fill="x", padx=22)

        # --- Estado del sistema ---
        titulo("ESTADO DEL SISTEMA", 30)
        est = ctk.CTkFrame(lado, fg_color=C_FONDO, corner_radius=12,
                           border_width=1, border_color=C_BORDE)
        est.pack(fill="x", padx=22)
        fila = ctk.CTkFrame(est, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(12, 2))
        self.punto = ctk.CTkLabel(fila, text="●", text_color=C_OK, font=ctk.CTkFont(FUENTE, 16))
        self.punto.pack(side="left")
        self.lbl_estado = ctk.CTkLabel(fila, text="Sistema listo", text_color=C_TEXTO,
                                       font=ctk.CTkFont(FUENTE, 13, "bold"))
        self.lbl_estado.pack(side="left", padx=8)
        self.lbl_detalle = ctk.CTkLabel(est, text="", text_color=C_TEXTO_SUAVE,
                                        font=ctk.CTkFont(FUENTE, 11), wraplength=220,
                                        justify="left", anchor="w")
        self.lbl_detalle.pack(fill="x", padx=14, pady=(0, 6))
        self.lbl_cargados = ctk.CTkLabel(est, text="", text_color=C_CIAN,
                                         font=ctk.CTkFont(FUENTE, 12), anchor="w")
        self.lbl_cargados.pack(fill="x", padx=14, pady=(0, 12))

        self.boton_detener = ctk.CTkButton(
            lado, text="■  Cerrar simulaciones abiertas", height=34, corner_radius=10,
            fg_color="transparent", border_width=1, border_color=C_ERROR,
            text_color=C_ERROR, hover_color="#3A1E2E",
            font=ctk.CTkFont(FUENTE, 12, "bold"), command=self._detener_todo)
        self.boton_detener.pack(fill="x", padx=22, pady=(14, 0))

        # --- Leyenda ---
        titulo("LEYENDA", 28)
        for clave in ("web", "escritorio", "consola"):
            texto, fondo, color = BADGES[clave]
            ctk.CTkLabel(lado, text=f"  {texto}  ", fg_color=fondo, text_color=color,
                         corner_radius=10, height=22, font=ctk.CTkFont(FUENTE, 10, "bold")
                         ).pack(anchor="w", padx=22, pady=2)
        ctk.CTkLabel(lado, text="Las apps web se abren en el navegador;\n"
                                "las demás, en su propia ventana.",
                     text_color=C_TEXTO_SUAVE, font=ctk.CTkFont(FUENTE, 11),
                     justify="left", anchor="w").pack(fill="x", padx=22, pady=(10, 0))

    # ---------------- Zona de tarjetas con scroll ----------------
    def _crear_zona_tarjetas(self):
        zona = ctk.CTkFrame(self, fg_color=C_FONDO, corner_radius=0)
        zona.grid(row=1, column=1, sticky="nsew")
        zona.grid_rowconfigure(1, weight=1)
        zona.grid_columnconfigure(0, weight=1)

        self.lbl_resultados = ctk.CTkLabel(zona, text="", text_color=C_TEXTO_SUAVE,
                                           font=ctk.CTkFont(FUENTE, 13), anchor="w")
        self.lbl_resultados.grid(row=0, column=0, sticky="ew", padx=28, pady=(18, 0))

        self.scroll = ctk.CTkScrollableFrame(
            zona, fg_color=C_FONDO, corner_radius=0,
            scrollbar_button_color=C_BORDE, scrollbar_button_hover_color=C_CIAN)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(18, 10), pady=(6, 14))
        self.scroll.bind("<Configure>", self._al_redimensionar)

    def _al_redimensionar(self, _evento=None):
        # Pequeña espera para no reconstruir en cada píxel
        if self._temporizador:
            self.after_cancel(self._temporizador)
        self._temporizador = self.after(120, self._reconstruir)

    # ---------------- Filtrado y construcción de la cuadrícula ----------------
    def _coincide(self, p):
        texto = self.var_busqueda.get().strip().lower()
        filtro = self.var_filtro.get()
        tipo = self.tipos[p["archivo"]]
        if filtro == "Web" and tipo != "web":
            return False
        if filtro == "Escritorio" and tipo not in ("escritorio", "consola"):
            return False
        campos = f"{p['titulo']} {p['autor']} {p.get('descripcion', '')} {BADGES[tipo][0]}"
        return texto in campos.lower()

    def _reconstruir(self, forzar=False):
        ancho = max(self.scroll.winfo_width(), 400)
        columnas = max(1, min(4, ancho // 330))
        if columnas == self.columnas and not forzar:
            return
        self.columnas = columnas

        for t in self._tarjetas:
            t.destroy()
        self._tarjetas.clear()
        for c in range(4):
            self.scroll.grid_columnconfigure(c, weight=1 if c < columnas else 0, uniform="col")

        visibles = [(i, p) for i, p in enumerate(PROYECTOS, start=1) if self._coincide(p)]
        for n, (indice, p) in enumerate(visibles):
            tarjeta = Tarjeta(self.scroll, indice, p, self.tipos[p["archivo"]], self._lanzar)
            tarjeta.grid(row=n // columnas, column=n % columnas, padx=10, pady=10, sticky="nsew")
            self._tarjetas.append(tarjeta)

        total = len(PROYECTOS)
        self.lbl_resultados.configure(
            text=f"Mostrando {len(visibles)} de {total} módulos"
                 if visibles else "Sin resultados para la búsqueda actual.")
        self.lbl_cargados.configure(text=f"{total} proyectos cargados")

    # ---------------- Ejecución y estado ----------------
    def _lanzar(self, proyecto):
        proceso = ejecutar_proyecto(proyecto["archivo"])
        if proceso is not None:
            self.procesos.append((proyecto["titulo"], proceso))
            self._actualizar_estado()

    def _vigilar_procesos(self):
        """Cada 1 s retira los procesos que ya terminaron y refresca el estado."""
        self.procesos = [(t, p) for t, p in self.procesos if p.poll() is None]
        self._actualizar_estado()
        self.after(1000, self._vigilar_procesos)

    def _actualizar_estado(self):
        if self.procesos:
            self.punto.configure(text_color=C_AVISO)
            n = len(self.procesos)
            self.lbl_estado.configure(text=f"Ejecutando ({n})")
            self.lbl_detalle.configure(text="\n".join(f"▶ {t}" for t, _ in self.procesos))
            self.boton_detener.configure(state="normal")
        else:
            self.punto.configure(text_color=C_OK)
            self.lbl_estado.configure(text="Sistema listo")
            self.lbl_detalle.configure(text="Ninguna simulación en ejecución.")
            self.boton_detener.configure(state="disabled")

    def _detener_todo(self):
        for _, p in self.procesos:
            try:
                p.terminate()
            except OSError:
                pass
        self.procesos.clear()
        self._actualizar_estado()

    def _cerrar(self):
        if self.procesos and not messagebox.askyesno(
                "Salir", "Hay simulaciones abiertas.\n¿Cerrarlas y salir del menú?"):
            return
        self._detener_todo()
        self.destroy()


if __name__ == "__main__":
    MenuPrincipal().mainloop()