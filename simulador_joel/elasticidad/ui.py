"""Interfaz Streamlit del ensayo; el cálculo y los datos viven fuera de la UI."""
from pathlib import Path
from .formatting import format_strain


def main():
    import streamlit as st
    import plotly.graph_objects as go
    from .materials import MATERIALS, SOURCE
    from .simulation import run_simulation, run_sweep, compare_materials, sensitivity, regression
    from .export import csv_text, save_runs, readings_csv_text
    from .excel_export import excel_bytes
    from .scene import machine_html
    from .validation import validate_module
    import json

    st.set_page_config(page_title="Ensayo de tracción | Joel Campos", layout="wide")
    assets = Path(__file__).resolve().parent / "assets"
    st.html(f"<style>{(assets / 'app.css').read_text(encoding='utf-8')}</style>")

    def style_chart(figure, *, title, x_title, y_title, height=380):
        """Un mismo estilo legible para la curva y las comparaciones."""
        figure.update_layout(
            title=dict(text=title, font=dict(size=17, color="#26372f"), x=0),
            xaxis_title=x_title, yaxis_title=y_title, height=height,
            margin=dict(l=12, r=20, t=58, b=25),
            paper_bgcolor="#f6f5f0", plot_bgcolor="#f6f5f0",
            font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#526058"),
            colorway=["#315a4f", "#ad7652", "#65899b", "#918155"],
            legend=dict(orientation="h", y=-0.24, x=0, title=None),
        )
        figure.update_xaxes(showgrid=True, gridcolor="#e0e4dc", zeroline=False,
                            showline=True, linecolor="#cbd3c9", ticks="outside", tickcolor="#cbd3c9")
        figure.update_yaxes(showgrid=True, gridcolor="#e0e4dc", zeroline=False, showline=False)
        return figure

    st.caption("FÍSICA II / LABORATORIO DE ELASTICIDAD")
    st.title("Ensayo de tracción")
    st.markdown("Una probeta, una carga y la deformación que producen. Ajusta el ensayo y compara sus resultados.")
    st.caption("Joel Gerardo Campos Ochoa · UNTELS · 2026-II · Grupo 1")
    directory = Path(__file__).resolve().parents[1] / "datos" / "corridas"

    with st.sidebar:
        st.header("Preparar ensayo")
        st.subheader("Probeta y carga")
        mid = st.selectbox(
            "Material", list(MATERIALS) + ["custom"],
            format_func=lambda x: MATERIALS[x]["name"] if x in MATERIALS else "Personalizado",
        )
        force = st.number_input("Fuerza final F (N)", min_value=0.0, max_value=1e7, value=1000.0, step=100.0)
        area = st.number_input("Sección inicial A (mm²)", min_value=0.1, max_value=1e6, value=100.0, step=10.0)
        length = st.number_input("Longitud inicial L₀ (mm)", min_value=1.0, max_value=1e6, value=1000.0, step=50.0)
        st.divider()
        st.subheader("Propiedades del material")
        edit = st.checkbox("Editar E", value=mid == "custom", disabled=mid == "custom")
        default_e = MATERIALS.get(mid, {"young_modulus_Pa": 200e9})["young_modulus_Pa"] / 1e9
        modulus = st.number_input(
            "Módulo de Young E (GPa)", min_value=0.001, max_value=2000.0,
            value=default_e, key=f"modulus_{mid}", disabled=not edit,
        )
        use_limit = st.checkbox("Indicar límite elástico de la muestra")
        limit = st.number_input(
            "Límite elástico (MPa)", min_value=0.01, max_value=10000.0,
            value=250.0, disabled=not use_limit,
        )
        if use_limit:
            st.caption("250 MPa es un ejemplo editable. Usa un dato documentado de tu muestra; el límite de proporcionalidad, si está disponible.")
        st.divider()
        submit = st.button("Ejecutar y guardar corrida", type="primary", width="stretch")
        if st.button("Validar experimento", width="stretch"):
            st.session_state["benchmark"] = validate_module()
        with st.expander("Acerca del proyecto"):
            st.write("Módulo G1 · Influencia de la carga en deformaciones elásticas de materiales estructurales.")
            st.caption("Versión 0.2 · Interfaz provisional en Streamlit, pendiente de la tecnología y plantilla común de la clase.")
            st.caption("Las entradas se convierten al Sistema Internacional antes del cálculo.")
            st.caption("Modelo: carga axial, material homogéneo, sección constante y pequeñas deformaciones. Sin plasticidad, rotura ni dinámica temporal.")

    params = dict(material_id=mid, force_N=force, area_m2=area * 1e-6, length_m=length * 1e-3)
    if edit or mid == "custom":
        params["young_modulus_Pa"] = modulus * 1e9
    if use_limit:
        params["elastic_limit_Pa"] = limit * 1e6

    if submit:
        try:
            result = run_simulation(params)
            path = save_runs([result], directory)
            st.session_state["result"] = result
            st.success(f"Simulación {result['simulation_number']} guardada. Puedes descargar su Excel debajo de la tabla.")
        except (ValueError, OSError) as exc:
            st.error(str(exc))
    if "benchmark" in st.session_state:
        benchmark = st.session_state["benchmark"]
        if benchmark["passed"]:
            st.success("Validación preliminar correcta: caso patrón y ejemplo 12.8 de OpenStax.")
        else:
            st.error("Una comprobación de la validación preliminar falló.")
        st.caption("Consulta las tablas de referencia, resultado y diferencia en Modelo y validación.")

    result = st.session_state.get("result")
    preview = result is None
    if preview:
        try:
            # La vista previa no persiste corridas ni sustituye el último ensayo guardado.
            result = run_simulation(params)
        except ValueError as exc:
            st.error(str(exc))
            return
    p, r = result["params"], result["results"]
    # Los controles pendientes nunca se mezclan con una corrida ya calculada.
    effective = {k: v for k, v in p.items() if k != "modulus_source"}
    st.divider()
    if preview:
        st.caption("Vista previa · ejecuta el ensayo para guardar sus resultados.")
    else:
        st.caption(
            f"Simulación {result['simulation_number']} · F = {p['force_N']:g} N · A = {p['area_m2'] * 1e6:g} mm²"
            f" · L₀ = {p['length_m'] * 1000:g} mm · E = {p['young_modulus_Pa'] / 1e9:g} GPa"
        )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Esfuerzo σ", f"{format_strain(r['stress_Pa'] / 1e6)} MPa",
              help="Fuerza repartida sobre la sección inicial: σ = F/A. Un MPa equivale a un N/mm².")
    c2.metric("Deformación ε", format_strain(r["strain"]),
              help="Deformación unitaria, sin unidades: alargamiento dividido entre longitud inicial.")
    c3.metric("Alargamiento ΔL", f"{format_strain(r['elongation_m'] * 1000)} mm",
              help="Cuánto aumenta la longitud de la probeta. Es el valor real, sin aumento visual.")
    c4.metric("Longitud final", f"{format_strain(r['final_length_m'] * 1000, precision=10)} mm",
              help="Longitud inicial más alargamiento: L = L₀ + ΔL.")
    with st.expander("¿Qué significan estos resultados?"):
        st.write("**Esfuerzo σ:** carga dividida entre sección inicial. Indica la fuerza por unidad de área; se expresa en MPa.")
        st.write("**Deformación ε:** alargamiento dividido entre longitud inicial. Es una proporción, sin unidades.")
        st.write("**Alargamiento ΔL:** cuánto aumenta la longitud, en milímetros. **Longitud final:** longitud inicial más ese aumento.")
        st.write(f"En este ensayo, una longitud inicial de **{format_strain(p['length_m'] * 1000)} mm** aumenta **{format_strain(r['elongation_m'] * 1000)} mm**. "
                 f"Por eso ε = **{format_strain(r['strain'])}**, equivalente al **{format_strain(r['strain'] * 100)} %** de la longitud inicial.")
        st.caption("La animación puede aumentar visualmente ese alargamiento. Los indicadores, tablas y archivos conservan los valores reales.")
    if not preview:
        st.caption("Los resultados corresponden a esta corrida. Para aplicar cambios del panel, ejecuta el ensayo de nuevo.")
    for message in result["warnings"]:
        if message.startswith("Sin límite elástico documentado"):
            st.caption(message)
        else:
            st.warning(message)

    tabs = st.tabs(["Ensayo", "Comparar escenarios", "Modelo y validación"])
    with tabs[0]:
        left, right = st.columns([1.65, 1], gap="large")
        with left:
            max_amp = min(10000.0, 0.7 / r["strain"]) if r["strain"] > 0 else 10000.0
            with st.expander("Escala de la animación"):
                amp = st.number_input(
                    "Aumento visual del alargamiento", min_value=min(0.000001, max_amp), max_value=max_amp,
                    value=min(1000.0, max_amp),
                    key=f"amp_preview_{r['strain']:.12g}" if preview else "amp_" + result["run_id"], format="%.6g",
                )
                st.caption("Amplifica solo el alargamiento para hacerlo visible. Las lecturas, tablas y archivos conservan los valores físicos reales.")
            st.iframe(machine_html(result, amp), height=900)
            st.caption("Arrastra para girar · Rueda para acercar. La animación recorre estados de equilibrio; su duración no representa el tiempo real del ensayo. Sin contracción lateral.")
        with right:
            curve = result["curve"]
            fig = go.Figure(go.Scatter(
                x=[v["strain"] for v in curve], y=[v["stress_Pa"] / 1e6 for v in curve],
                mode="lines", line=dict(color="#315a4f", width=3), name="Modelo de Hooke",
                hovertemplate="ε = %{x:.6g}<br>σ = %{y:.6g} MPa<extra></extra>",
            ))
            fig.add_trace(go.Scatter(
                x=[r["strain"]], y=[r["stress_Pa"] / 1e6], mode="markers",
                marker=dict(color="#315a4f", size=9, line=dict(color="#f6f5f0", width=2)),
                showlegend=False, hovertemplate="Estado final<br>ε = %{x:.6g}<br>σ = %{y:.6g} MPa<extra></extra>",
            ))
            if p["elastic_limit_Pa"] is not None:
                fig.add_hline(y=p["elastic_limit_Pa"] / 1e6, line_dash="dash", line_color="#ad7652", annotation_text="Límite indicado")
            style_chart(fig, title="Respuesta esfuerzo–deformación",
                        x_title="Deformación ε (adimensional)", y_title="Esfuerzo σ (MPa)")
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            if result["domain"] == "outside":
                st.caption("La línea fuera del dominio es extrapolación matemática; no representa fluencia.")
            st.subheader("Lecturas del ensayo")
            st.dataframe([
                {"Carga (N)": p["force_N"] * i / 10, "Esfuerzo (MPa)": r["stress_Pa"] * i / 10 / 1e6,
                 "Deformación (1)": r["strain"] * i / 10, "Alargamiento (mm)": r["elongation_m"] * i / 10 * 1000}
                for i in range(11)
            ], hide_index=True, width="stretch")
            st.caption("Excel incluye la tabla completa con colores, unidades y formato numérico. CSV y JSON están disponibles para trabajar con los datos.")
            if preview:
                st.caption("Ejecuta y guarda la corrida para descargar el Excel como Simulación 1, Simulación 2, etc.")
            st.download_button("Descargar Excel con formato", excel_bytes(result),
                               f"Simulacion {result.get('simulation_number', 1)}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary", disabled=preview)
            with st.expander("Opciones avanzadas de descarga"):
                st.caption("CSV para análisis de datos; JSON para conservar todos los parámetros, unidades y estados.")
                file_label = f"Simulacion {result['simulation_number']}" if not preview else "Vista previa"
                st.download_button("Descargar tabla del ensayo (CSV)", readings_csv_text(result).encode("utf-8-sig"),
                                   f"{file_label} lecturas.csv", "text/csv")
                st.download_button("Descargar datos completos (JSON)",
                                   json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8"),
                                   f"{file_label}.json", "application/json")

    with tabs[1]:
        st.subheader("Comparar materiales")
        st.write("Observa qué material se alarga más con la misma carga, sección y longitud inicial.")
        selected_materials = st.multiselect("Materiales a comparar", list(MATERIALS), default=list(MATERIALS),
                                           format_func=lambda mid: MATERIALS[mid]['name'].replace(' (genérico)', ''))
        st.caption("Esta comparación usa el E nominal de cada material. El E editado y el límite de una muestra del ensayo no se aplican a otros materiales.")
        if st.button("Comparar materiales", type="primary"):
            if len(selected_materials) < 2:
                st.warning("Selecciona al menos dos materiales para comparar.")
            else:
                try:
                    st.session_state['material_comparison'] = compare_materials(p, selected_materials)
                except ValueError as exc:
                    st.error(str(exc))
        material_results = st.session_state.get('material_comparison')
        if material_results:
            cp = material_results[0]['params']
            st.caption(f"Comparación calculada con F = {format_strain(cp['force_N'])} N · A = {format_strain(cp['area_m2']*1e6)} mm² · L₀ = {format_strain(cp['length_m']*1000)} mm. Para aplicar cambios, vuelve a pulsar Comparar materiales.")
            material_figure = go.Figure()
            material_rows = []
            for item in material_results:
                ip, ir = item['params'], item['results']
                name = MATERIALS[ip['material_id']]['name'].replace(' (genérico)', '')
                material_figure.add_trace(go.Scatter(
                    x=[ip['force_N']*i/(len(item['curve'])-1) for i in range(len(item['curve']))],
                    y=[point['strain']*ip['length_m']*1000 for point in item['curve']],
                    mode='lines', name=name, line=dict(width=3),
                    hovertemplate='Carga = %{x:.6g} N<br>Alargamiento = %{y:.6g} mm<extra>%{fullData.name}</extra>'))
                material_rows.append({'Material': name, 'E nominal (GPa)': format_strain(ip['young_modulus_Pa']/1e9),
                                      'Esfuerzo final (MPa)': format_strain(ir['stress_Pa']/1e6),
                                      'Deformación ε': format_strain(ir['strain']), 'Alargamiento final (mm)': format_strain(ir['elongation_m']*1000)})
            style_chart(material_figure, title='Alargamiento de cada material bajo la misma carga',
                        x_title='Carga F (N)', y_title='Alargamiento ΔL (mm)', height=420)
            st.plotly_chart(material_figure, width='stretch', config={'displayModeBar': False})
            st.dataframe(material_rows, hide_index=True, width='stretch')
            if cp['force_N'] == 0:
                st.write("Con carga cero, los materiales seleccionados tienen alargamiento nulo en este modelo.")
            else:
                st.write("A igual carga y geometría, un E menor produce mayor alargamiento. El esfuerzo final es el mismo porque depende de F y A.")
            st.caption("Propiedades nominales educativas. Sin un límite documentado para cada muestra, su rango lineal real queda sin confirmar.")
            if any(item['domain'] == 'outside' for item in material_results):
                st.warning("Hay respuestas fuera del criterio de pequeñas deformaciones: son extrapolaciones de Hooke.")
            with st.expander('Opciones avanzadas de la comparación'):
                st.download_button('Descargar comparación de materiales (CSV)', csv_text(material_results).encode('utf-8-sig'),
                                   'Comparacion de materiales.csv', 'text/csv')
        st.divider()
        st.subheader("Comparar cargas y secciones")
        st.write("Compara cargas y secciones manteniendo el material, L₀ y E del ensayo mostrado.")
        c1, c2, c3 = st.columns(3)
        maximum = c1.number_input("Carga máxima del barrido (N)", 0.0, 1e7, max(1000.0, p["force_N"]))
        count = c2.number_input("Número de cargas (incluye cero)", 2, 101, 11)
        areas_text = c3.text_input("Secciones (mm²), separadas por ;", "50;100;200")
        if st.button("Generar y guardar barrido"):
            try:
                areas = [float(x.strip()) * 1e-6 for x in areas_text.split(";")]
                base = {k: v for k, v in effective.items() if v is not None}
                results = run_sweep(base, [maximum * i / (count - 1) for i in range(count)], areas)
                save_runs(results, directory)
                st.session_state["sweep"] = results
            except (ValueError, OSError) as exc:
                st.error(str(exc))
        results = st.session_state.get("sweep")
        if results:
            st.caption("Barrido guardado. Los controles se aplican al generar un nuevo barrido.")
            fig = go.Figure()
            for area_value in sorted({v["params"]["area_m2"] for v in results}):
                group = [v for v in results if v["params"]["area_m2"] == area_value]
                fig.add_trace(go.Scatter(
                    x=[v["params"]["force_N"] for v in group],
                    y=[v["results"]["elongation_m"] * 1000 for v in group],
                    mode="lines+markers", line=dict(width=2.5), marker=dict(size=5),
                    name=f"A = {area_value * 1e6:g} mm²",
                ))
            style_chart(fig, title="Cómo cambian carga y alargamiento",
                        x_title="Carga F (N)", y_title="Alargamiento ΔL (mm)", height=420)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            st.dataframe([v["params"] | v["results"] | {"domain": v["domain"]} for v in results], hide_index=True)
            outside = sum(v["domain"] == "outside" for v in results)
            if outside:
                st.warning(f"{outside} casos fuera del dominio: extrapolaciones, excluidas del ajuste.")
            fit = regression(results)
            if fit:
                st.write(f"Ajuste σ–ε: pendiente = {fit['slope_Pa'] / 1e9:.6g} GPa; R² = {fit['r_squared']:.6g}.")
                st.caption(fit["note"])
            st.download_button("Descargar dataset CSV", csv_text(results).encode("utf-8-sig"), "barrido.csv", "text/csv")
        st.write("A E y L₀ constantes, duplicar F duplica ε y ΔL; duplicar A los reduce a la mitad. Las sensibilidades relativas son +1 para F (cuando F > 0) y −1 para A.")
        with st.expander("Opciones avanzadas del barrido"):
            st.json(sensitivity(result))

    with tabs[2]:
        st.subheader("Validación del simulador")
        benchmark = st.session_state.get('benchmark')
        if benchmark is None:
            st.info("Pulsa Validar experimento en el panel lateral para comparar el cálculo con dos referencias conocidas.")
        else:
            fields = {'stress_Pa': ('Esfuerzo σ', 'MPa', 1e-6), 'strain': ('Deformación ε', 'sin unidad', 1),
                      'elongation_m': ('Alargamiento ΔL', 'mm', 1000), 'final_length_m': ('Longitud final', 'mm', 1000)}
            for heading, case in [('Caso patrón analítico', benchmark['analytical']), ('Ejemplo publicado de OpenStax', benchmark['literature'])]:
                st.markdown(f"**{heading}**")
                rows = []
                for field, check in case['checks'].items():
                    label, unit, scale = fields[field]
                    percent = check.get('percent_difference', check.get('percent_error'))
                    rows.append({'Magnitud': label if unit == 'sin unidad' else f'{label} ({unit})',
                                 'Referencia': format_strain(check['reference']*scale),
                                 'Resultado': format_strain(check['calculated']*scale),
                                 'Diferencia (%)': 'No definida (referencia cero)' if percent is None else format_strain(percent),
                                 'Estado': 'Correcta' if check['passed'] else 'Revisar'})
                st.dataframe(rows, hide_index=True, width='stretch')
            st.caption("Caso patrón: F = 1000 N, A = 100 mm², L₀ = 1 m, E = 200 GPa. Tolerancia en SI: máximo entre 10⁻¹⁵ y |referencia| × 10⁻¹⁰.")
            st.caption("OpenStax 12.8: F = 5390 N, A = 30 mm², L₀ = 2 m, E = 200 GPa. Se acepta el redondeo publicado: 5 MPa y 0,05 mm. La diferencia de aproximadamente 0,185 % corresponde a ese redondeo; no es error experimental.")
            st.markdown(f"[Consultar el ejemplo de referencia]({benchmark['literature']['source']['url']})")
            st.write("Estas comprobaciones verifican el modelo analítico. No se realizaron mediciones físicas.")
            with st.expander('Opciones avanzadas de validación'):
                st.json(benchmark)
                st.download_button('Descargar informe de validación', json.dumps(benchmark, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8'),
                                   'validacion_preliminar.json', 'application/json')
        st.divider()
        st.subheader("El modelo detrás del ensayo")
        st.latex(r"\sigma=\frac{F}{A},\quad\varepsilon=\frac{\sigma}{E},\quad\Delta L=\varepsilon L_0=\frac{FL_0}{AE}")
        st.write("Carga axial, material homogéneo, sección constante y pequeñas deformaciones. La ley de Hooke describe la respuesta elástica lineal; no predice plasticidad ni rotura.")
        st.write("El error de consistencia compara dos expresiones equivalentes. Validar experimento ejecuta un caso patrón y el ejemplo 12.8 de OpenStax. El informe distingue la tolerancia numérica del redondeo de la referencia publicada. Estas comprobaciones no demuestran concordancia experimental.")
        with st.expander("Opciones avanzadas de consistencia interna"):
            st.json(result["validation"])
        st.write("Criterios: σ ≤ límite indicado y ε ≤ 1 %. El 1 % es un umbral didáctico configurable en el código, no una propiedad universal. Un límite de fluencia por sí solo no garantiza proporcionalidad exacta.")
        st.write("E explícito prevalece sobre la biblioteca. Las propiedades genéricas son educativas; aleación, tratamiento y temperatura pueden cambiarlas.")
        st.markdown(f"[Fuente de módulos nominales: OpenStax, tabla 12.1]({SOURCE})")
        with st.expander("Opciones avanzadas de la corrida"):
            st.json(result)
