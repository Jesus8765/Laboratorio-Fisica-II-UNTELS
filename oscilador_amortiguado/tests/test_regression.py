"""Pruebas de referencia (regresión) de run_simulation.
Garantizan que las claves y valores EXISTENTES no cambien al refactorizar (las claves nuevas están permitidas).
  python tests/test_regresion.py             -> compara contra tests/golden/baseline.json
  python tests/test_regresion.py --generar   -> (re)crea el baseline (solo con el código original verificado)
Comparación: huella SHA-256 exacta; si difiere (otra versión de NumPy/SciPy) se acepta con rtol=1e-9."""
import hashlib, json, math, os, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from simulador import run_simulation            # a través del puente de compatibilidad

BASE = os.path.join(AQUI, "golden", "baseline.json")
BC = 2 * math.sqrt(1.0 * 20.0)                  # amortiguamiento crítico de m=1, k=20
CASOS = {
    "patron_sub":        dict(m=1, k=20, b=2, x0=0.1, v0=0),
    "sin_amortiguar":    dict(m=1, k=20, b=0, x0=0.1, v0=0),
    "critico":           dict(m=1, k=20, b=BC, x0=0.1, v0=0),
    "sobre":             dict(m=1, k=20, b=30, x0=0.1, v0=0),
    "sub_v0":            dict(m=1, k=20, b=2, x0=0.1, v0=0.5),
    "sub_x0_cero":       dict(m=1, k=20, b=2, x0=0.0, v0=1.0),
    "sub_debil":         dict(m=1, k=20, b=0.01, x0=0.1, v0=0),
    "sub_otra_masa":     dict(m=0.5, k=200, b=1, x0=-0.2, v0=0.3),
    "sobre_v0_negativo": dict(m=2, k=50, b=40, x0=-0.2, v0=1.0),
}
INVALIDOS = [dict(m=0, k=20, b=2, x0=.1, v0=0), dict(m=1, k=-5, b=2, x0=.1, v0=0), dict(m=1, k=20, b=-1, x0=.1, v0=0),
             dict(m=1, k=20, b=2, x0="a", v0=0), dict(k=20, b=2, x0=.1, v0=0)]


def huella(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()


def resumen(v):
    """Resumen comparable con tolerancia: listas -> longitud + 20 muestras + suma."""
    if isinstance(v, list) and v and all(isinstance(q, (int, float)) for q in v):
        idx = sorted({round(i * (len(v) - 1) / 19) for i in range(20)})
        return {"n": len(v), "muestra": [v[i] for i in idx], "suma": sum(v)}
    return v


def cerca(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(cerca(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(cerca(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    return a == b


def instantanea(r):
    """Huella y resumen de cada clave de primer nivel y de cada clave de 'derivados'."""
    d = {k: {"sha": huella(v), "res": resumen(v)} for k, v in r.items() if k != "derivados"}
    d["derivados"] = {k: {"sha": huella(v), "res": v} for k, v in r["derivados"].items()}
    return d


def generar():
    base = {n: {"params": p, "datos": instantanea(run_simulation(p))} for n, p in CASOS.items()}
    os.makedirs(os.path.dirname(BASE), exist_ok=True)
    json.dump(base, open(BASE, "w", encoding="utf-8"), indent=1, sort_keys=True)
    print(f"Baseline creado: {len(base)} casos -> {BASE}")


def probar():
    base = json.load(open(BASE, encoding="utf-8"))
    fallos, exactos = [], 0
    for nombre, ref in base.items():
        r = run_simulation(ref["params"])
        act = instantanea(r)
        for k, v in ref["datos"].items():
            if k not in act:
                fallos.append(f"{nombre}: falta la clave '{k}'"); continue
            if k == "derivados":
                for kd, vd in v.items():
                    if kd not in act[k]: fallos.append(f"{nombre}: falta derivados.{kd}")
                    elif act[k][kd]["sha"] == vd["sha"]: exactos += 1
                    elif not cerca(act[k][kd]["res"], vd["res"]): fallos.append(f"{nombre}: cambió derivados.{kd}")
            elif act[k]["sha"] == v["sha"]: exactos += 1
            elif not cerca(act[k]["res"], v["res"]): fallos.append(f"{nombre}: cambió '{k}'")
    for p in INVALIDOS:
        try:
            run_simulation(p); fallos.append(f"debió rechazar {p}")
        except ValueError:
            pass
    nuevas = sorted(set(r) - set(base[next(iter(base))]["datos"]))
    print(f"{len(base)} casos · {exactos} claves idénticas bit a bit · {len(INVALIDOS)} entradas inválidas rechazadas")
    if nuevas: print("claves nuevas (permitidas):", nuevas)
    print("RESULTADO:", "OK ✔ nada existente cambió" if not fallos else "FALLO ✘\n  " + "\n  ".join(fallos))
    return not fallos


if __name__ == "__main__":
    if "--generar" in sys.argv: generar()
    else: sys.exit(0 if probar() else 1)