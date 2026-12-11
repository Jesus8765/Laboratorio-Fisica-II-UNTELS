# -*- coding: utf-8 -*-
"""
==============================================================================
SIMULACIONES COMPUTACIONALES FÍSICA II · LANZADOR INTEGRADOR (UNTELS)
==============================================================================
Instalación (una sola vez):   pip install customtkinter pillow
Ejecución:                    py menu_principal.py

Coloca este archivo junto a los proyectos de tus compañeros. Los proyectos
pueden estar en SUBCARPETAS (ej. "hooke/ui.py"): se ejecutan con su propia
carpeta como directorio de trabajo, de modo que sus archivos vecinos
(physics.py, escena.html, ...) se encuentren sin errores.

Opcional: guarda el logo institucional como  logo_untels.png  junto a este
archivo. Si no existe, se dibuja un emblema vectorial de respaldo.
==============================================================================
"""

import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

import customtkinter as ctk

try:                                    # Pillow: necesario solo para el logo PNG
    from PIL import Image
except ImportError:                     # sin Pillow se usa el emblema vectorial
    Image = None

# ----------------------------------------------------------------------------
# 1. DATOS INSTITUCIONALES (edita libremente)
# ----------------------------------------------------------------------------
UNIVERSIDAD = "Universidad Nacional Tecnológica de Lima Sur"
SIGLAS = "UNTELS"
FACULTAD = "Ingeniería de Sistemas"
CURSO = "Física II"
CICLO = "Ciclo 2026"
DOCENTE = "Dr. José Antonio Manco Chávez"
TITULO_APP = "Simulaciones Computacionales Física II"
ARCHIVO_LOGO = "logo_untels.png"

# ----------------------------------------------------------------------------
# 2. LISTA DE PROYECTOS  ← RELLENA AQUÍ LOS DATOS DE TUS COMPAÑEROS
#    Claves: "titulo", "autor", "archivo" (puede incluir subcarpeta), "descripcion"
#    El tipo (WEB / DESKTOP / CONSOLA) se detecta solo leyendo el archivo.
# ----------------------------------------------------------------------------
PROYECTOS = [
    {
        "titulo": "Análisis del caudal mediante la ecuación de continuidad y su simulación computacional en Python",
        "autor": "Jesus Quiñones Diaz",
        "archivo": "simulador_continuidad/simulador_continuidad.py",
        "descripcion": "Conservación de la masa en tuberías de sección variable: "
                       "velocidad, caudal, flujo másico y validación numérica.",
    },
   {
        "titulo": "Simulación de energía elástica almacenada en sistemas de resortes",
        "autor": "John Chura Mamani",
        "archivo": "comp_elasticidad/ui.py",
        "descripcion": "Una simulación de energía elástica almacenada en sistemas de resortes es una herramienta virtual interactiva que permite observar y medir cómo se acumula y transforma la energía mecánica al comprimir o estirar un resorte .",
    },
   {
        "titulo": "OSCILLA-LAB: Oscilador Amortiguado",
        "autor": "Fidela Lázaro Victorio",
        "descripcion": "Simulación interactiva de movimiento armónico amortiguado.",
        "archivo": "oscilador_amortiguado/main.py",
    },
    {
        "titulo": "Simulador Interactivo de Tubo de Venturi",
        "autor": "José Ramirez Valdivia",
        "descripcion": "Visualización de presión, partículas animadas y alertas de cavitación.",
        "archivo": "venturi_final/ui.py",
    },
{
        "titulo": "Laboratorio Virtual 3D - Hidrostática",
        "autor": "Bryan Mendez Huaman",
        "descripcion": "Simulación 3D de mecánica de fluidos con gráficas en vivo y exportación.",
        "archivo": "hidrostatica_3d/laboratorio_3d_hidrostatica.py",
    },
{
        "titulo": "Simulador de materiales mediante curvas esfuerzo-deformación",
        "autor": "Luis Diego Gutierrez Santillan",
        "descripcion": "Simulador que representa el comportamiento mecánico de varios materiales mediante sus curvas esfuerzo - deformación.",
        "archivo": "SIMULADOR/ui.py",
    },
{
        "titulo": "Simulador interactivo de Máquina térmica",
        "autor": "Luciano Torres Torres",
        "descripcion": "",
        "archivo": "Maquina_Termica/simulador.py",
    },
{
        "titulo": "Energía en MAS sincronizada",
        "autor": "Rubén Levi Jacay Mendoza",
        "descripcion": "Simulador interactivo de conservación y transferencia de energía (K, U, E) en Movimiento Armónico Simple con validación numérica RK4 vs. Euler.",
        "archivo": "mas_energia_jacay/energia_mas_jacay.py",
    },
{
        "titulo": "Simulador Elasticidad",
        "autor": "Joel Campos Ochoa",
        "descripcion": "",
        "archivo": "simulador_joel/app.py",
    },
{
        "titulo": "Simulador y Comparador de Trayectorias en Sistemas Masa-Resorte para Analizar la Influencia de las Condiciones Iniciales en el Movimiento Armónico Simple",
        "autor": "Jesus Eduardo Lopez Caceres",
        "descripcion": "Simulador interactivo en Python que compara soluciones analíticas y numéricas (Euler, Euler-Cromer y RK4) del MAS masa-resorte según condiciones iniciales, energía, espacio de fases y convergencia.",
        "archivo": "MAS/MAS.py",
    },
{
        "titulo": "Simulador Campo Eléctrico",
        "autor": "Jhony Gerardo Urbina",
        "descripcion": "",
        "archivo": "campo_electrico/Electrico3.py"
    },
{
        "titulo": "Predicción del límite elástico mediante simulación de esfuerzos mecánicos en barras de acero estructural",
        "autor": "Sebastian Rossell Celestino Ochoa",
        "descripcion": "Predice el límite elástico y la carga crítica de barras de acero con curva σ–ε y flexión",
        "archivo": "simulador_elastico/app.py"
    },
{
        "titulo": "Resonancia en un sistema masa–resorte–amortiguador: efecto del amortiguamiento",
        "autor": "Nicol Lucia Leon Huarocc",
        "descripcion": "Simulador interactivo que muestra cómo el coeficiente de amortiguamiento modifica la frecuencia ",
        "archivo": "simulador_resonancia/main.py"
    },
{
        "titulo": "Viga deformable paramétrica",
        "autor": "Jhulianno Johao De la Cruz La Madrid",
        "descripcion": "Simulador de la flecha de una viga elástica (voladizo o simplemente apoyada) según su geometría, con comparación contra la solución analítica.",
        "archivo": "viga_deformable/ui.py"
    },
{
        "titulo": "Cuerdas Tirantes",
        "autor": "Paolo Lopez Chinguel",
        "descripcion": "",
        "archivo": "cuerdas_tirantes/cuerdas_tirantes.py"
    },
]
# Si es True, los programas de CONSOLA (que usan input()) se abren en una
# ventana de consola propia en Windows, para poder escribir en ellos.
ABRIR_CONSOLA_NUEVA = True

# ----------------------------------------------------------------------------
# 3. TEMAS VISUALES (se cambian con un clic desde la cabecera)
# ----------------------------------------------------------------------------
TEMAS = {
    "Noche Azul UNTELS": dict(
        fondo="#0D1626", sidebar="#0B0E14", card="#13203A", hover="#18294A",
        borde="#22314F", acento="#38BDF8", acento_hover="#7DD3FC"),
    "Obsidiana Ámbar": dict(
        fondo="#0F1012", sidebar="#0A0A0B", card="#17181B", hover="#1E1F23",
        borde="#2A2B30", acento="#F59E0B", acento_hover="#FBBF24"),
    "Púrpura Cósmico": dict(
        fondo="#120B24", sidebar="#0C0818", card="#1A1033", hover="#22164A",
        borde="#33245E", acento="#A78BFA", acento_hover="#C4B5FD"),
    "Océano Profundo": dict(
        fondo="#06161C", sidebar="#031014", card="#0B2530", hover="#103341",
        borde="#164455", acento="#2DD4BF", acento_hover="#5EEAD4"),
}
TEMA_INICIAL = "Noche Azul UNTELS"

# Colores comunes a todos los temas
C_TEXTO = "#F4F6F8"          # blanco humo
C_SUAVE = "#8FA0BA"          # gris pizarra
C_ORO = "#D4AF37"            # dorado institucional
C_NAVY = "#0B2A5B"           # azul marino del emblema
C_OK = "#34D399"
C_AVISO = "#F59E0B"
C_ERROR = "#F87171"
C_TEXTO_BOTON = "#07111F"    # texto sobre el color de acento

# Badges de entorno: texto, fondo, texto
BADGES = {
    "web": ("WEB", "#0E4F66", "#BDF0FF"),
    "escritorio": ("DESKTOP", "#2E3F5E", "#DCE6F7"),
    "consola": ("CONSOLA", "#5C4710", "#FFEFC2"),
    "faltante": ("NO ENCONTRADO", "#6E1D1D", "#FFDCDC"),
}

FUENTE = "Segoe UI"          # se cambia a "Inter" si está instalada
CARPETA_BASE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------------------
# 4. LÓGICA DE EJECUCIÓN (conservada: subcarpetas, Streamlit, consola, escritorio)
# ----------------------------------------------------------------------------
def ruta_proyecto(nombre_archivo):
    """Ruta absoluta y normalizada del proyecto (admite subcarpetas)."""
    return os.path.normpath(os.path.join(CARPETA_BASE, nombre_archivo))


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
    graficas = (r"^\s*(import|from)\s+"
                r"(tkinter|customtkinter|pygame|PyQt\d|PySide\d|turtle|matplotlib)")
    return ("input(" in codigo) and not re.search(graficas, codigo, re.MULTILINE)


def detectar_tipo(nombre_archivo):
    """Clasifica el proyecto: 'web', 'escritorio', 'consola' o 'faltante'."""
    ruta = ruta_proyecto(nombre_archivo)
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
    ruta_script = os.path.normpath(os.path.join(CARPETA_BASE, nombre_archivo))
    carpeta_trabajo = os.path.dirname(ruta_script)   # carpeta propia del proyecto

    # 1) El archivo debe existir
    if not os.path.isfile(ruta_script):
        messagebox.showerror(
            "Archivo no encontrado",
            f"No se encontró «{nombre_archivo}» en:\n{CARPETA_BASE}\n\n"
            "Copia el archivo/carpeta aquí o corrige el nombre en PROYECTOS.")
        return None

    codigo = leer_codigo(ruta_script)
    try:
        if usa_streamlit(codigo):
            # 2) Streamlit: crea credenciales vacías para que no pida correo
            carpeta_st = os.path.join(os.path.expanduser("~"), ".streamlit")
            os.makedirs(carpeta_st, exist_ok=True)
            cred_st = os.path.join(carpeta_st, "credentials.toml")
            if not os.path.exists(cred_st):
                with open(cred_st, "w", encoding="utf-8") as f:
                    f.write('[general]\nemail = ""\n')

            return subprocess.Popen(
                [sys.executable, "-m", "streamlit", "run", ruta_script,
                 "--browser.gatherUsageStats", "false"],
                cwd=carpeta_trabajo)

        # 3) Programa independiente (escritorio o consola)
        flags = subprocess.CREATE_NEW_CONSOLE if sys.platform.startswith("win") else 0
        return subprocess.Popen(
            [sys.executable, ruta_script],
            cwd=carpeta_trabajo,
            creationflags=flags)
    except Exception as exc:  # noqa: BLE001
        messagebox.showerror("No se pudo ejecutar", f"{nombre_archivo}\n\n{exc}")
        return None


# ----------------------------------------------------------------------------
# 5. COMPONENTES VISUALES
# ----------------------------------------------------------------------------
def recortar(texto, maximo=105):
    """Limita la descripción a ~2 líneas."""
    texto = (texto or "").strip() or "Simulación interactiva de Física II."
    return texto if len(texto) <= maximo else texto[:maximo - 1].rstrip() + "…"


def crear_logo(master, tam, fondo):
    """Logo: usa logo_untels.png (CTkImage + Pillow) si existe; si no, dibuja
    un emblema vectorial institucional (azul marino y dorado) en un Canvas."""
    ruta = os.path.join(CARPETA_BASE, ARCHIVO_LOGO)
    if Image is not None and os.path.isfile(ruta):
        try:
            img = Image.open(ruta).convert("RGBA")
            escala = min(tam / img.width, tam / img.height)
            w, h = max(1, int(img.width * escala)), max(1, int(img.height * escala))
            remuestreo = getattr(Image, "Resampling", Image).LANCZOS
            img = img.resize((w * 2, h * 2), remuestreo)       # 2x para nitidez
            imagen = ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))
            etiqueta = ctk.CTkLabel(master, image=imagen, text="", fg_color="transparent")
            etiqueta.imagen = imagen                           # evita que se libere
            return etiqueta
        except Exception:  # noqa: BLE001  (PNG dañado → se usa el emblema)
            pass

    cv = tk.Canvas(master, width=tam, height=tam, bg=fondo, highlightthickness=0)
    m = 2
    cv.create_oval(m, m, tam - m, tam - m, fill=C_NAVY, outline=C_ORO, width=3)
    r = tam * 0.34
    c = tam / 2
    cv.create_oval(c - r, c - r, c + r, c + r, outline=C_ORO, width=1)      # anillo
    cv.create_oval(c - r, c - r * 0.42, c + r, c + r * 0.42, outline=C_ORO, width=2)
    cv.create_oval(c - r * 0.42, c - r, c + r * 0.42, c + r, outline=C_ORO, width=2)
    d = tam * 0.07
    cv.create_oval(c - d, c - d, c + d, c + d, fill=C_ORO, outline=C_ORO)   # núcleo
    return cv


class Tarjeta(ctk.CTkFrame):
    """Tarjeta de un proyecto: borde de 1 px que se ilumina con el acento."""

    def __init__(self, master, tema, indice, proyecto, tipo, al_ejecutar):
        super().__init__(master, fg_color=tema["card"], corner_radius=14,
                         border_width=1, border_color=tema["borde"])
        self.tema = tema

        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(16, 0))
        ctk.CTkLabel(fila, text=f"MÓDULO {indice:02d}", text_color=tema["acento"],
                     font=ctk.CTkFont(FUENTE, 11, "bold")).pack(side="left")
        texto, fondo, color = BADGES[tipo]
        ctk.CTkLabel(fila, text=f"  {texto}  ", fg_color=fondo, text_color=color,
                     corner_radius=8, height=20,
                     font=ctk.CTkFont(FUENTE, 10, "bold")).pack(side="right")

        ctk.CTkLabel(self, text=proyecto["titulo"], text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE, 18, "bold"), wraplength=270,
                     justify="left", anchor="w").pack(fill="x", padx=18, pady=(10, 4))
        ctk.CTkLabel(self, text=recortar(proyecto.get("descripcion")), text_color=C_SUAVE,
                     font=ctk.CTkFont(FUENTE, 12), wraplength=270, justify="left",
                     anchor="nw", height=38).pack(fill="x", padx=18)

        ctk.CTkFrame(self, height=1, fg_color=tema["borde"]).pack(fill="x", padx=18, pady=(12, 8))
        ctk.CTkLabel(self, text=f"Autor · {proyecto['autor']}", text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE, 12), anchor="w"
                     ).pack(fill="x", padx=18, pady=(0, 12))

        boton = ctk.CTkButton(
            self, text="Ejecutar Simulación   →", height=38, corner_radius=10,
            fg_color=tema["acento"], hover_color=tema["acento_hover"],
            text_color=C_TEXTO_BOTON, font=ctk.CTkFont(FUENTE, 13, "bold"),
            command=lambda: al_ejecutar(proyecto))
        boton.pack(fill="x", padx=18, pady=(0, 18))
        if tipo == "faltante":
            boton.configure(fg_color="#3B4659", hover_color="#4A566C", text_color=C_TEXTO)

        self._enlazar_hover(self)

    # ---- hover: el borde brilla con el color de acento ----
    def _enlazar_hover(self, widget):
        widget.bind("<Enter>", self._entra, add="+")
        widget.bind("<Leave>", self._sale, add="+")
        for hijo in widget.winfo_children():
            self._enlazar_hover(hijo)

    def _entra(self, _e=None):
        self.configure(fg_color=self.tema["hover"], border_color=self.tema["acento"])

    def _sale(self, _e=None):
        x, y = self.winfo_pointerxy()
        x0, y0 = self.winfo_rootx(), self.winfo_rooty()
        if not (x0 <= x < x0 + self.winfo_width() and y0 <= y < y0 + self.winfo_height()):
            self.configure(fg_color=self.tema["card"], border_color=self.tema["borde"])


# ----------------------------------------------------------------------------
# 6. VENTANA PRINCIPAL
# ----------------------------------------------------------------------------
class MenuPrincipal(ctk.CTk):
    def __init__(self):
        super().__init__()
        global FUENTE
        familias = set(tkfont.families())
        FUENTE = "Inter" if "Inter" in familias else ("Segoe UI" if "Segoe UI" in familias else FUENTE)

        ctk.set_appearance_mode("dark")
        self.title(f"{TITULO_APP} · {SIGLAS}")
        self.geometry("1280x800")
        self.minsize(1120, 660)

        self.nombre_tema = TEMA_INICIAL
        self.T = TEMAS[self.nombre_tema]
        self.procesos = []                                   # [(titulo, Popen)]
        self.tipos = {p["archivo"]: detectar_tipo(p["archivo"]) for p in PROYECTOS}
        self.var_busqueda = tk.StringVar()
        self.columnas = 0
        self._tarjetas = []
        self._temporizador = None

        self.var_busqueda.trace_add("write", lambda *_: self._reconstruir_tarjetas(True))
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

        self._construir_ui()
        self._vigilar_procesos()

    # ------------------------------------------------------------------
    # Construcción de toda la interfaz (se repite al cambiar de tema)
    # ------------------------------------------------------------------
    def _construir_ui(self):
        T = self.T
        self.configure(fg_color=T["fondo"])
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._crear_sidebar()
        self._crear_area_principal()
        self.update_idletasks()
        self._reconstruir_tarjetas(True)
        self._actualizar_estado()

    # ---------------- Sidebar compacto (250 px) ----------------
    def _crear_sidebar(self):
        T = self.T
        sb = ctk.CTkFrame(self, fg_color=T["sidebar"], corner_radius=0, width=250)
        sb.grid(row=0, column=0, sticky="ns")
        sb.grid_propagate(False)

        # Logo + nombre
        marca = ctk.CTkFrame(sb, fg_color="transparent")
        marca.pack(fill="x", padx=20, pady=(24, 0))
        crear_logo(marca, 56, T["sidebar"]).pack(side="left")
        txt = ctk.CTkFrame(marca, fg_color="transparent")
        txt.pack(side="left", padx=12)
        ctk.CTkLabel(txt, text=SIGLAS, text_color=C_TEXTO, anchor="w",
                     font=ctk.CTkFont(FUENTE, 20, "bold")).pack(anchor="w")
        ctk.CTkLabel(txt, text="Lima Sur", text_color=C_SUAVE, anchor="w",
                     font=ctk.CTkFont(FUENTE, 11)).pack(anchor="w")

        # Badge dorado FÍSICA II
        ctk.CTkLabel(sb, text=f"  {CURSO.upper()}  ", text_color="#2A1F00", fg_color=C_ORO,
                     corner_radius=8, height=22, font=ctk.CTkFont(FUENTE, 11, "bold")
                     ).pack(anchor="w", padx=20, pady=(14, 0))

        # Buscador
        ctk.CTkLabel(sb, text="BUSCAR", text_color=C_SUAVE, anchor="w",
                     font=ctk.CTkFont(FUENTE, 10, "bold")).pack(fill="x", padx=22, pady=(26, 6))
        ctk.CTkEntry(sb, textvariable=self.var_busqueda, height=38, corner_radius=10,
                     placeholder_text="Tema o autor…", fg_color=T["card"],
                     border_color=T["borde"], text_color=C_TEXTO,
                     font=ctk.CTkFont(FUENTE, 13)).pack(fill="x", padx=20)

        # Acceso rápido
        ctk.CTkLabel(sb, text="NAVEGACIÓN", text_color=C_SUAVE, anchor="w",
                     font=ctk.CTkFont(FUENTE, 10, "bold")).pack(fill="x", padx=22, pady=(24, 6))
        ctk.CTkButton(
            sb, text=f"▦   Todos los Módulos          {len(PROYECTOS)}", anchor="w",
            height=38, corner_radius=10, fg_color=T["card"], hover_color=T["hover"],
            text_color=T["acento"], font=ctk.CTkFont(FUENTE, 13, "bold"),
            command=lambda: self.var_busqueda.set("")).pack(fill="x", padx=20)

        # --- Parte inferior: botón detener (abajo del todo) y estado del sistema ---
        self.boton_detener = ctk.CTkButton(
            sb, text="■  Cerrar simulaciones abiertas", height=34, corner_radius=10,
            fg_color="transparent", border_width=1, border_color=C_ERROR,
            text_color=C_ERROR, hover_color="#3A1E2A", text_color_disabled="#5B6578",
            font=ctk.CTkFont(FUENTE, 12, "bold"), command=self._detener_todo)
        self.boton_detener.pack(side="bottom", fill="x", padx=20, pady=(8, 22))

        est = ctk.CTkFrame(sb, fg_color=T["card"], corner_radius=12,
                           border_width=1, border_color=T["borde"])
        est.pack(side="bottom", fill="x", padx=20)
        ctk.CTkLabel(est, text="ESTADO DEL SISTEMA", text_color=C_SUAVE, anchor="w",
                     font=ctk.CTkFont(FUENTE, 10, "bold")).pack(fill="x", padx=14, pady=(12, 4))
        fila = ctk.CTkFrame(est, fg_color="transparent")
        fila.pack(fill="x", padx=14)
        self.punto = ctk.CTkLabel(fila, text="●", text_color=C_OK, font=ctk.CTkFont(FUENTE, 15))
        self.punto.pack(side="left")
        self.lbl_estado = ctk.CTkLabel(fila, text="Sistema listo", text_color=C_TEXTO,
                                       font=ctk.CTkFont(FUENTE, 13, "bold"))
        self.lbl_estado.pack(side="left", padx=8)
        self.lbl_detalle = ctk.CTkLabel(est, text="", text_color=C_SUAVE, anchor="w",
                                        justify="left", wraplength=190,
                                        font=ctk.CTkFont(FUENTE, 11))
        self.lbl_detalle.pack(fill="x", padx=14, pady=(2, 12))

    # ---------------- Cabecera minimalista + tarjetas ----------------
    def _crear_area_principal(self):
        T = self.T
        zona = ctk.CTkFrame(self, fg_color=T["fondo"], corner_radius=0)
        zona.grid(row=0, column=1, sticky="nsew")
        zona.grid_columnconfigure(0, weight=1)
        zona.grid_rowconfigure(1, weight=1)
        self.zona = zona
        zona.bind("<Configure>", self._al_redimensionar)

        # ---- Cabecera ----
        cab = ctk.CTkFrame(zona, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=28, pady=(22, 6))
        cab.grid_columnconfigure(0, weight=1)

        izq = ctk.CTkFrame(cab, fg_color="transparent")
        izq.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(izq, text=TITULO_APP, text_color=C_TEXTO, anchor="w",
                     font=ctk.CTkFont(FUENTE, 24, "bold")).pack(anchor="w")
        ctk.CTkLabel(izq, text=f"{UNIVERSIDAD} · {FACULTAD} · {CICLO}", text_color=C_SUAVE,
                     anchor="w", font=ctk.CTkFont(FUENTE, 12)).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(izq, text=f"Docente: {DOCENTE}", text_color=T["acento"], anchor="w",
                     font=ctk.CTkFont(FUENTE, 12, "bold")).pack(anchor="w", pady=(2, 0))

        der = ctk.CTkFrame(cab, fg_color="transparent")
        der.grid(row=0, column=1, sticky="e", padx=(16, 0))
        k1, self.kpi_total = self._kpi(der, "MÓDULOS CARGADOS", str(len(PROYECTOS)))
        k1.pack(side="left", padx=(0, 10))
        k2, self.kpi_ejec = self._kpi(der, "EN EJECUCIÓN", "0")
        k2.pack(side="left", padx=(0, 10))
        self._selector_tema(der).pack(side="left")

        # ---- Cuadrícula con scroll ----
        self.scroll = ctk.CTkScrollableFrame(
            zona, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=T["borde"], scrollbar_button_hover_color=T["acento"])
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(18, 10), pady=(6, 14))

    def _kpi(self, master, etiqueta, valor):
        T = self.T
        f = ctk.CTkFrame(master, fg_color=T["card"], corner_radius=12,
                         border_width=1, border_color=T["borde"])
        ctk.CTkLabel(f, text=etiqueta, text_color=C_SUAVE, anchor="w",
                     font=ctk.CTkFont(FUENTE, 10, "bold")).pack(fill="x", padx=14, pady=(9, 0))
        lbl = ctk.CTkLabel(f, text=valor, text_color=T["acento"], anchor="w",
                           font=ctk.CTkFont(FUENTE, 24, "bold"))
        lbl.pack(fill="x", padx=14, pady=(0, 8))
        return f, lbl

    def _selector_tema(self, master):
        T = self.T
        f = ctk.CTkFrame(master, fg_color=T["card"], corner_radius=12,
                         border_width=1, border_color=T["borde"])
        ctk.CTkLabel(f, text=f"TEMA · {self.nombre_tema.upper()}", text_color=C_SUAVE,
                     anchor="w", font=ctk.CTkFont(FUENTE, 10, "bold")
                     ).pack(fill="x", padx=14, pady=(9, 6))
        fila = ctk.CTkFrame(f, fg_color="transparent")
        fila.pack(padx=14, pady=(0, 12), anchor="w")
        for nombre, paleta in TEMAS.items():
            activo = nombre == self.nombre_tema
            ctk.CTkButton(
                fila, text="", width=26, height=26, corner_radius=13,
                fg_color=paleta["acento"], hover_color=paleta["acento_hover"],
                border_width=3 if activo else 1,
                border_color=C_TEXTO if activo else paleta["borde"],
                command=lambda n=nombre: self._cambiar_tema(n)).pack(side="left", padx=3)
        return f

    # ------------------------------------------------------------------
    # Cambio de tema: reconstruye la interfaz conservando búsqueda y procesos
    # ------------------------------------------------------------------
    def _cambiar_tema(self, nombre):
        if nombre == self.nombre_tema:
            return
        if self._temporizador:
            self.after_cancel(self._temporizador)
            self._temporizador = None
        self.nombre_tema = nombre
        self.T = TEMAS[nombre]
        for hijo in self.winfo_children():
            hijo.destroy()
        self._tarjetas = []
        self.columnas = 0
        self._construir_ui()

    # ---------------- Filtrado y cuadrícula responsiva ----------------
    def _al_redimensionar(self, _e=None):
        if self._temporizador:
            self.after_cancel(self._temporizador)
        self._temporizador = self.after(120, self._reconstruir_tarjetas)

    def _coincide(self, p):
        texto = self.var_busqueda.get().strip().lower()
        tipo = self.tipos[p["archivo"]]
        campos = f"{p['titulo']} {p['autor']} {p.get('descripcion', '')} {BADGES[tipo][0]}"
        return texto in campos.lower()

    def _reconstruir_tarjetas(self, forzar=False):
        self._temporizador = None
        if not hasattr(self, "scroll") or not self.scroll.winfo_exists():
            return
        ancho = max(self.zona.winfo_width() - 60, 360)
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
            tarjeta = Tarjeta(self.scroll, self.T, indice, p,
                              self.tipos[p["archivo"]], self._lanzar)
            tarjeta.grid(row=n // columnas, column=n % columnas, padx=9, pady=9, sticky="nsew")
            self._tarjetas.append(tarjeta)

        if not visibles:
            vacio = ctk.CTkLabel(self.scroll, text="Sin resultados para la búsqueda actual.",
                                 text_color=C_SUAVE, font=ctk.CTkFont(FUENTE, 14))
            vacio.grid(row=0, column=0, columnspan=4, pady=60)
            self._tarjetas.append(vacio)

    # ---------------- Ejecución, vigilancia y estado ----------------
    def _lanzar(self, proyecto):
        proceso = ejecutar_proyecto(proyecto["archivo"])
        if proceso is not None:
            self.procesos.append((proyecto["titulo"], proceso))
            self._actualizar_estado()

    def _vigilar_procesos(self):
        """Cada 1 s retira los procesos terminados y refresca el estado."""
        self.procesos = [(t, p) for t, p in self.procesos if p.poll() is None]
        self._actualizar_estado()
        self.after(1000, self._vigilar_procesos)

    def _actualizar_estado(self):
        try:
            n = len(self.procesos)
            self.kpi_ejec.configure(text=str(n))
            if n:
                self.punto.configure(text_color=C_AVISO)
                self.lbl_estado.configure(text=f"Ejecutando ({n})")
                self.lbl_detalle.configure(text="\n".join(f"▶ {t}" for t, _ in self.procesos))
                self.boton_detener.configure(state="normal")
            else:
                self.punto.configure(text_color=C_OK)
                self.lbl_estado.configure(text="Sistema listo")
                self.lbl_detalle.configure(text="Ninguna simulación abierta.")
                self.boton_detener.configure(state="disabled")
        except (tk.TclError, AttributeError):
            pass            # los widgets se están reconstruyendo (cambio de tema)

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