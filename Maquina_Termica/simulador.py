import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
import csv


# ==========================================================
# SIMULADOR INTERACTIVO DE MÁQUINA TÉRMICA
# Física II - Trabajo Aplicativo
# ==========================================================


# ----------------------------------------------------------
# FUNCIÓN PARA CALCULAR LOS PARÁMETROS TERMODINÁMICOS
# ----------------------------------------------------------

def calcular():

    try:
        # Lectura de los valores ingresados por el usuario
        QH = float(entrada_QH.get())
        QC = float(entrada_QC.get())
        TH = float(entrada_TH.get())
        TC = float(entrada_TC.get())

        # Validación de los datos
        if QH <= 0 or QC <= 0:
            messagebox.showerror(
                "Error",
                "Los valores de QH y QC deben ser mayores que cero."
            )
            return

        if TH <= 0 or TC <= 0:
            messagebox.showerror(
                "Error",
                "Las temperaturas deben ser mayores que cero."
            )
            return

        if QH <= QC:
            messagebox.showerror(
                "Error",
                "Para obtener trabajo positivo debe cumplirse QH > QC."
            )
            return

        if TH <= TC:
            messagebox.showerror(
                "Error",
                "Debe cumplirse TH > TC para una máquina térmica."
            )
            return

        # --------------------------------------------------
        # CÁLCULOS TERMODINÁMICOS
        # --------------------------------------------------

        # Primera ley de la termodinámica
        # QH = W + QC
        W = QH - QC

        # Eficiencia térmica
        eta = W / QH

        # Eficiencia de Carnot
        eta_carnot = 1 - (TC / TH)

        # Conversión a porcentaje
        eta_porcentaje = eta * 100
        eta_carnot_porcentaje = eta_carnot * 100

        # Validación mediante balance energético
        balance = QH - (W + QC)

        # Error porcentual del balance
        error_balance = abs(balance / QH) * 100

        # --------------------------------------------------
        # MOSTRAR RESULTADOS
        # --------------------------------------------------

        resultado_W.set(f"{W:.2f} J")
        resultado_eta.set(f"{eta_porcentaje:.2f} %")
        resultado_carnot.set(f"{eta_carnot_porcentaje:.2f} %")
        resultado_balance.set(f"{balance:.6f} J")
        resultado_error.set(f"{error_balance:.6f} %")

        # Guardar escenario actual
        escenario = [
            QH,
            QC,
            TH,
            TC,
            W,
            eta_porcentaje,
            eta_carnot_porcentaje
        ]

        escenarios.append(escenario)

        actualizar_tabla()

    except ValueError:
        messagebox.showerror(
            "Error",
            "Ingrese únicamente valores numéricos."
        )


# ----------------------------------------------------------
# ACTUALIZAR TABLA DE ESCENARIOS
# ----------------------------------------------------------

def actualizar_tabla():

    # Eliminar información anterior
    for elemento in tabla.get_children():
        tabla.delete(elemento)

    # Insertar los escenarios almacenados
    for i, escenario in enumerate(escenarios, start=1):

        QH, QC, TH, TC, W, eta, eta_c = escenario

        tabla.insert(
            "",
            "end",
            values=(
                i,
                f"{QH:.2f}",
                f"{QC:.2f}",
                f"{TH:.2f}",
                f"{TC:.2f}",
                f"{W:.2f}",
                f"{eta:.2f}",
                f"{eta_c:.2f}"
            )
        )


# ----------------------------------------------------------
# LIMPIAR CAMPOS
# ----------------------------------------------------------

def limpiar():

    entrada_QH.delete(0, tk.END)
    entrada_QC.delete(0, tk.END)
    entrada_TH.delete(0, tk.END)
    entrada_TC.delete(0, tk.END)

    resultado_W.set("-")
    resultado_eta.set("-")
    resultado_carnot.set("-")
    resultado_balance.set("-")
    resultado_error.set("-")


# ----------------------------------------------------------
# GRÁFICA DE EFICIENCIA VS QH
# ----------------------------------------------------------

def grafica_QH():

    if len(escenarios) == 0:
        messagebox.showwarning(
            "Advertencia",
            "Primero debe ingresar y calcular al menos un escenario."
        )
        return

    QH = [e[0] for e in escenarios]
    eta = [e[5] for e in escenarios]

    plt.figure(figsize=(8, 5))

    plt.plot(
        QH,
        eta,
        marker="o"
    )

    plt.title("Eficiencia térmica en función de QH")
    plt.xlabel("Calor suministrado QH (J)")
    plt.ylabel("Eficiencia térmica (%)")
    plt.grid(True)

    plt.show()


# ----------------------------------------------------------
# GRÁFICA DE EFICIENCIA VS QC
# ----------------------------------------------------------

def grafica_QC():

    if len(escenarios) == 0:
        messagebox.showwarning(
            "Advertencia",
            "Primero debe ingresar y calcular al menos un escenario."
        )
        return

    QC = [e[1] for e in escenarios]
    eta = [e[5] for e in escenarios]

    plt.figure(figsize=(8, 5))

    plt.plot(
        QC,
        eta,
        marker="o"
    )

    plt.title("Efecto de QC sobre la eficiencia térmica")
    plt.xlabel("Calor rechazado QC (J)")
    plt.ylabel("Eficiencia térmica (%)")
    plt.grid(True)

    plt.show()


# ----------------------------------------------------------
# GRÁFICA DE CARNOT VS TEMPERATURA
# ----------------------------------------------------------

def grafica_carnot():

    if len(escenarios) == 0:
        messagebox.showwarning(
            "Advertencia",
            "Primero debe ingresar y calcular al menos un escenario."
        )
        return

    TH = [e[2] for e in escenarios]
    eta_c = [e[6] for e in escenarios]

    plt.figure(figsize=(8, 5))

    plt.plot(
        TH,
        eta_c,
        marker="o"
    )

    plt.title("Eficiencia de Carnot en función de TH")
    plt.xlabel("Temperatura de la fuente caliente TH (K)")
    plt.ylabel("Eficiencia de Carnot (%)")
    plt.grid(True)

    plt.show()


# ----------------------------------------------------------
# COMPARACIÓN ENTRE EFICIENCIA REAL DEL MODELO Y CARNOT
# ----------------------------------------------------------

def grafica_comparacion():

    if len(escenarios) == 0:
        messagebox.showwarning(
            "Advertencia",
            "Primero debe ingresar y calcular al menos un escenario."
        )
        return

    numeros = range(1, len(escenarios) + 1)

    eta = [e[5] for e in escenarios]
    eta_c = [e[6] for e in escenarios]

    plt.figure(figsize=(8, 5))

    plt.plot(
        numeros,
        eta,
        marker="o",
        label="Eficiencia térmica"
    )

    plt.plot(
        numeros,
        eta_c,
        marker="s",
        label="Eficiencia de Carnot"
    )

    plt.title("Comparación entre eficiencia térmica y eficiencia de Carnot")
    plt.xlabel("Número de escenario")
    plt.ylabel("Eficiencia (%)")
    plt.legend()
    plt.grid(True)

    plt.show()


# ----------------------------------------------------------
# GRÁFICA DEL TRABAJO NETO
# ----------------------------------------------------------

def grafica_trabajo():

    if len(escenarios) == 0:
        messagebox.showwarning(
            "Advertencia",
            "Primero debe ingresar y calcular al menos un escenario."
        )
        return

    numeros = range(1, len(escenarios) + 1)
    trabajo = [e[4] for e in escenarios]

    plt.figure(figsize=(8, 5))

    plt.bar(
        numeros,
        trabajo
    )

    plt.title("Trabajo neto por escenario")
    plt.xlabel("Número de escenario")
    plt.ylabel("Trabajo neto W (J)")
    plt.grid(axis="y")

    plt.show()


# ----------------------------------------------------------
# EXPORTAR RESULTADOS
# ----------------------------------------------------------

def exportar_csv():

    if len(escenarios) == 0:
        messagebox.showwarning(
            "Advertencia",
            "No existen escenarios para exportar."
        )
        return

    archivo = filedialog.asksaveasfilename(
        defaultextension=".csv",
        filetypes=[
            ("Archivo CSV", "*.csv"),
            ("Todos los archivos", "*.*")
        ]
    )

    if archivo:

        with open(
            archivo,
            mode="w",
            newline="",
            encoding="utf-8"
        ) as f:

            escritor = csv.writer(f)

            escritor.writerow([
                "Escenario",
                "QH (J)",
                "QC (J)",
                "TH (K)",
                "TC (K)",
                "W (J)",
                "Eficiencia (%)",
                "Carnot (%)"
            ])

            for i, escenario in enumerate(escenarios, start=1):

                escritor.writerow([
                    i,
                    *escenario
                ])

        messagebox.showinfo(
            "Exportación",
            "Los resultados fueron exportados correctamente."
        )


# ==========================================================
# CONFIGURACIÓN DE LA VENTANA PRINCIPAL
# ==========================================================

ventana = tk.Tk()

ventana.title(
    "Simulador Interactivo de Máquina Térmica - Física II"
)

ventana.geometry("1050x720")

ventana.resizable(True, True)


# ----------------------------------------------------------
# LISTA DE ESCENARIOS
# ----------------------------------------------------------

escenarios = []


# ==========================================================
# TÍTULO PRINCIPAL
# ==========================================================

titulo = ttk.Label(
    ventana,
    text="SIMULADOR INTERACTIVO DE MÁQUINA TÉRMICA",
    font=("Arial", 18, "bold")
)

titulo.pack(pady=15)


subtitulo = ttk.Label(
    ventana,
    text="Análisis computacional de eficiencia energética",
    font=("Arial", 11)
)

subtitulo.pack(pady=5)


# ==========================================================
# FRAME DE ENTRADAS
# ==========================================================

frame_entrada = ttk.LabelFrame(
    ventana,
    text="Parámetros de entrada"
)

frame_entrada.pack(
    padx=20,
    pady=10,
    fill="x"
)


# QH

ttk.Label(
    frame_entrada,
    text="Calor suministrado QH (J):"
).grid(
    row=0,
    column=0,
    padx=10,
    pady=10
)

entrada_QH = ttk.Entry(
    frame_entrada,
    width=15
)

entrada_QH.grid(
    row=0,
    column=1,
    padx=10,
    pady=10
)


# QC

ttk.Label(
    frame_entrada,
    text="Calor rechazado QC (J):"
).grid(
    row=0,
    column=2,
    padx=10,
    pady=10
)

entrada_QC = ttk.Entry(
    frame_entrada,
    width=15
)

entrada_QC.grid(
    row=0,
    column=3,
    padx=10,
    pady=10
)


# TH

ttk.Label(
    frame_entrada,
    text="Temperatura caliente TH (K):"
).grid(
    row=1,
    column=0,
    padx=10,
    pady=10
)

entrada_TH = ttk.Entry(
    frame_entrada,
    width=15
)

entrada_TH.grid(
    row=1,
    column=1,
    padx=10,
    pady=10
)


# TC

ttk.Label(
    frame_entrada,
    text="Temperatura fría TC (K):"
).grid(
    row=1,
    column=2,
    padx=10,
    pady=10
)

entrada_TC = ttk.Entry(
    frame_entrada,
    width=15
)

entrada_TC.grid(
    row=1,
    column=3,
    padx=10,
    pady=10
)


# ==========================================================
# BOTONES PRINCIPALES
# ==========================================================

frame_botones = ttk.Frame(ventana)

frame_botones.pack(
    pady=10
)


ttk.Button(
    frame_botones,
    text="Calcular",
    command=calcular
).grid(
    row=0,
    column=0,
    padx=5
)


ttk.Button(
    frame_botones,
    text="Limpiar",
    command=limpiar
).grid(
    row=0,
    column=1,
    padx=5
)


ttk.Button(
    frame_botones,
    text="Exportar CSV",
    command=exportar_csv
).grid(
    row=0,
    column=2,
    padx=5
)


# ==========================================================
# RESULTADOS
# ==========================================================

frame_resultados = ttk.LabelFrame(
    ventana,
    text="Resultados del cálculo"
)

frame_resultados.pack(
    padx=20,
    pady=10,
    fill="x"
)


resultado_W = tk.StringVar(value="-")
resultado_eta = tk.StringVar(value="-")
resultado_carnot = tk.StringVar(value="-")
resultado_balance = tk.StringVar(value="-")
resultado_error = tk.StringVar(value="-")


ttk.Label(
    frame_resultados,
    text="Trabajo neto W:"
).grid(
    row=0,
    column=0,
    padx=10,
    pady=8
)

ttk.Label(
    frame_resultados,
    textvariable=resultado_W
).grid(
    row=0,
    column=1,
    padx=10
)


ttk.Label(
    frame_resultados,
    text="Eficiencia térmica:"
).grid(
    row=0,
    column=2,
    padx=10
)

ttk.Label(
    frame_resultados,
    textvariable=resultado_eta
).grid(
    row=0,
    column=3,
    padx=10
)


ttk.Label(
    frame_resultados,
    text="Eficiencia de Carnot:"
).grid(
    row=1,
    column=0,
    padx=10,
    pady=8
)

ttk.Label(
    frame_resultados,
    textvariable=resultado_carnot
).grid(
    row=1,
    column=1,
    padx=10
)


ttk.Label(
    frame_resultados,
    text="Balance energético:"
).grid(
    row=1,
    column=2,
    padx=10
)

ttk.Label(
    frame_resultados,
    textvariable=resultado_balance
).grid(
    row=1,
    column=3,
    padx=10
)


ttk.Label(
    frame_resultados,
    text="Error del balance:"
).grid(
    row=2,
    column=0,
    padx=10,
    pady=8
)

ttk.Label(
    frame_resultados,
    textvariable=resultado_error
).grid(
    row=2,
    column=1,
    padx=10
)


# ==========================================================
# TABLA DE ESCENARIOS
# ==========================================================

frame_tabla = ttk.LabelFrame(
    ventana,
    text="Escenarios simulados"
)

frame_tabla.pack(
    padx=20,
    pady=10,
    fill="both",
    expand=True
)


columnas = (
    "Escenario",
    "QH",
    "QC",
    "TH",
    "TC",
    "W",
    "Eta",
    "Carnot"
)


tabla = ttk.Treeview(
    frame_tabla,
    columns=columnas,
    show="headings"
)


for columna in columnas:

    tabla.heading(
        columna,
        text=columna
    )

    tabla.column(
        columna,
        width=100,
        anchor="center"
    )


tabla.pack(
    fill="both",
    expand=True
)


# ==========================================================
# BOTONES DE GRÁFICAS
# ==========================================================

frame_graficas = ttk.Frame(ventana)

frame_graficas.pack(
    pady=10
)


ttk.Button(
    frame_graficas,
    text="Eficiencia vs QH",
    command=grafica_QH
).grid(
    row=0,
    column=0,
    padx=5
)


ttk.Button(
    frame_graficas,
    text="Eficiencia vs QC",
    command=grafica_QC
).grid(
    row=0,
    column=1,
    padx=5
)


ttk.Button(
    frame_graficas,
    text="Carnot vs TH",
    command=grafica_carnot
).grid(
    row=0,
    column=2,
    padx=5
)


ttk.Button(
    frame_graficas,
    text="Comparar eficiencias",
    command=grafica_comparacion
).grid(
    row=0,
    column=3,
    padx=5
)


ttk.Button(
    frame_graficas,
    text="Trabajo por escenario",
    command=grafica_trabajo
).grid(
    row=0,
    column=4,
    padx=5
)


# ==========================================================
# INICIO DEL PROGRAMA
# ==========================================================

ventana.mainloop()