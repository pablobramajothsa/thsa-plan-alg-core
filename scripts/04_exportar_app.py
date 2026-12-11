"""
Paso 4 - Exporta los datos de las tres planillas a app/data/*.json para la app web.

Corre el paso 3 (03_generar_planes.py) para tomar el plan, la migración, el cutover y los riesgos
de una sola fuente, y lee la Base de Casos de Uso v1 y el Script de Prueba v0.

Uso:
    python 04_exportar_app.py <carpeta del proyecto>
"""
import datetime, json, os, runpy, sys
import openpyxl

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AQUI = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "app", "data")
os.makedirs(OUT, exist_ok=True)

sys.argv = [os.path.join(AQUI, "03_generar_planes.py"), ROOT]
G = runpy.run_path(sys.argv[0], run_name="plan")


def hoja(path, nombre):
    wb = openpyxl.load_workbook(path, read_only=True)
    rows = [r for r in wb[nombre].iter_rows(values_only=True)]
    return rows[0], [r for r in rows[1:] if r[0] is not None]


def s(v):
    if v is None:
        return ""
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.strftime("%Y-%m-%d")
    return v


def guardar(nombre, obj):
    with open(os.path.join(OUT, nombre), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    print(nombre, round(os.path.getsize(os.path.join(OUT, nombre)) / 1024), "KB")


BASE = os.path.join(ROOT, "ALG CORE - Base de Casos de Uso v1.xlsx")
SCRIPT = os.path.join(ROOT, "ALG CORE - Script de Prueba v0.xlsx")

# ---------------------------------------------------------------- casos de uso + prueba vertical + ciclo IT
h, cat = hoja(BASE, "Catálogo CU")
hp, pv = hoja(SCRIPT, "Pruebas Verticales")
PV = {r[hp.index("ID CU")]: r for r in pv}
IT = {r[0]: (r[9], r[10]) for r in G["casos_it"]}
cu = []
for r in cat:
    d = dict(zip(h, r))
    p = PV.get(d["ID CU"])
    ciclo, regr = IT.get(d["ID CU"], ("", "No"))
    cu.append([d["ID CU"], d["Negocio"], d["Nivel 0"], str(d["id N1"]), d["Nivel 1"], d["Acción / Funcionalidad"], s(d["Variables"]),
               s(d["Escenario"]), s(d["Detalle del caso"]), s(d["Resultado esperado"]), s(d["Responsable del Caso"]), d["Clase de caso"],
               d["Prioridad"], d["Vol. ALG 2025 (acción)"] or 0, s(d["Evidencia ALG (clase|acción|comprobante)"]), s(d["Tablas ALG"]),
               d["En Script v0"] == "Sí", p[0] if p else "", s(p[hp.index("Precondiciones")]) if p else "", s(p[hp.index("Pasos")]) if p else "",
               ciclo, regr == "Sí", s(d.get("Alcance")) or "En alcance", s(d.get("Sentencia SQL (ALG)"))])
guardar("cu.json", {"campos": ["id", "negocio", "n0", "idn1", "n1", "accion", "variables", "escenario", "detalle", "resultado", "responsable",
                               "clase", "prioridad", "vol", "evidencia", "tablas", "v0", "pv", "precond", "pasos", "ciclo", "regr", "alcance", "sql"], "filas": cu})

h, pr = hoja(BASE, "Procesos N1")
guardar("procesos.json", {"campos": [str(x) for x in h], "filas": [[s(v) for v in r] for r in pr]})

# ---------------------------------------------------------------- E2E, UAT, datos de prueba
h, e2e = hoja(SCRIPT, "E2E (Horizontal)")
guardar("e2e.json", {"campos": [str(x) for x in h[:12]], "filas": [[s(v) for v in r[:12]] for r in e2e],
                     "negocio_app": G["NEG_E2E"]})
guardar("uat.json", {"campos": ["id", "origen", "ref", "negocio", "idn1", "n1", "escenario", "resultado", "usuario", "ciclo"],
                     "filas": [[s(v) for v in r[:10]] for r in G["casos_uat"]]})
h, dp = hoja(SCRIPT, "Datos de Prueba")
guardar("datos.json", {"campos": [str(x) for x in h[:4]], "filas": [[s(v) for v in r[:4]] for r in dp]})
h, hal = hoja(BASE, "Hallazgos")

# ---------------------------------------------------------------- plan (fechas calculadas como en el Excel)
INICIO, OBJ = datetime.date(2027, 1, 4), datetime.date(2027, 10, 1)
ini, fin, tareas = {}, {}, []
for t in G["TAREAS"]:
    if t[1] == "Fase":
        continue
    idt, tipo, nom, resp, ent, pred, des, dur = t
    a = INICIO + datetime.timedelta(weeks=des) if not pred else fin[pred] + datetime.timedelta(days=(0 if dur == 0 else 3) + 7 * des)
    b = a if dur == 0 else a + datetime.timedelta(days=7 * dur - 3)
    ini[idt], fin[idt] = a, b
fase = None
for t in G["TAREAS"]:
    if t[1] == "Fase":
        fase = t[0]
        tareas.append({"id": t[0], "tipo": "Fase", "nombre": t[2]})
    else:
        tareas.append({"id": t[0], "tipo": t[1], "nombre": t[2], "resp": t[3], "entregable": t[4], "pred": t[5], "des": t[6], "dur": t[7],
                       "ini": s(ini[t[0]]), "fin": s(fin[t[0]]), "fase": fase})
for t in tareas:
    if t["tipo"] == "Fase":
        hijas = [x for x in tareas if x.get("fase") == t["id"]]
        t["ini"], t["fin"] = min(x["ini"] for x in hijas), max(x["fin"] for x in hijas)
salida_plan = fin["H6"]  # el hito H6 es el día de la salida en vivo
F = lambda idt: {"ini": s(ini[idt]), "fin": s(fin[idt])}
plan = {
    "inicio": s(INICIO), "objetivo": s(OBJ), "salida_plan": s(salida_plan), "holgura_sem": round((OBJ - salida_plan).days / 7, 1),
    "tareas": tareas,
    "estrategia": [list(x) for x in G["estr"]], "gng": [list(x) for x in G["gng"]], "contingencia": [list(x) for x in G["cont"]],
    "migracion": [[f"MIG-{i:02d}", t, o, n, ", ".join(tb), round(sum(G["TAB_MB"].get(x, 0) or 0 for x in tb), 1), c, v]
                  for i, (t, o, n, tb, c, v) in enumerate(G["MIG"], 1)],
    "cutover": [[f"CUT-{i:02d}", et, (f"D{d:+d}" if d else "D"), s(OBJ + datetime.timedelta(days=d)), act, resp, d]
                for i, (d, et, act, resp) in enumerate(G["CUT"], 1)],
    "riesgos": [[f"R-{i:02d}"] + list(x) for i, x in enumerate(G["RIES"], 1)],
    "estrategia_pruebas": [list(x) for x in G["comp"]], "severidad": [list(x) for x in G["sev"]], "circuito": [list(x) for x in G["circ"]],
    "interfaces": [list(x) for x in G["INTF"]],
    "rendimiento": [[a, b.replace(",", "."), c, d] for a, b, c, d in G["PERF"]],
    "ciclos": [{"id": "IT1", "tarea": "3.1", "nombre": "Funcional por proceso", **F("3.1")}, {"id": "IT2", "tarea": "3.3", "nombre": "Integrada (E2E)", **F("3.3")},
               {"id": "IT3", "tarea": "3.5", "nombre": "Regresión, migración y rendimiento", **F("3.5")},
               {"id": "UAT1", "tarea": "4.3", "nombre": "Escenarios por negocio y E2E", **F("4.3")},
               {"id": "UAT2", "tarea": "4.5", "nombre": "Regresión, día típico y cierre de mes", **F("4.5")}],
    "vol": G["VOL"], "meses": G["MESES"],
    "hallazgos": [[s(r[0]), s(r[1])] for r in hal],
    "usuarios_clave": {k: list(v.keys()) for k, v in G["RESP_NEG"].items()},
    "negocios": G["NEGOCIOS"],
}
guardar("plan.json", plan)
print("salida según plan:", salida_plan, "holgura:", plan["holgura_sem"])
