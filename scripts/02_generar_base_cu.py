"""
Paso 2 - Genera la Base de Casos de Uso y el Script de Prueba v0.

Entradas:
  - ALG CORE - Catálogo de Casos de Uso V2.xlsx  (hoja CalendarioFINAL)
  - datos/auditoria_resumen.csv                  (salida del paso 1)
  - Tablas_DB/*.csv                              (maestros y transacciones de ALG)
  - scripts/casuistica.py                        (casuística por proceso N1)

Salidas (en la carpeta raíz del proyecto):
  - ALG CORE - Base de Casos de Uso v1.xlsx
  - ALG CORE - Script de Prueba v0.xlsx

Uso:  python 02_generar_base_cu.py <carpeta raíz del proyecto>
"""
import csv, glob, itertools, json, os, re, sys, datetime
from collections import defaultdict, Counter
import duckdb, openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import casuistica as K

# Casos pedidos por los usuarios clave en sus planillas que el catálogo no tenía o cubría en parte
# (los arma scripts/05_validar_usuarios_clave.py). Van al final de su proceso como CU-<proceso>-UC-001…
_UC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "casos_usuarios_clave.json")
UC_X_N1 = {}
for _x in (json.load(open(_UC, encoding="utf-8")) if os.path.exists(_UC) else []):
    UC_X_N1.setdefault(_x["idn1"], []).append(_x)

# Sentencias SQL a medida de ALG (las arma scripts/06_sentencias_sql.py desde la exportación de ALG y la auditoría).
# Van al final de su proceso como CU-<proceso>-SQL-<código de la sentencia>.
_SQL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentencias_sql.json")
SQL_X_N1 = {}
for _x in (json.load(open(_SQL, encoding="utf-8"))["sentencias"] if os.path.exists(_SQL) else []):
    SQL_X_N1.setdefault(_x["n1"], []).append(_x)
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_DMY = lambda f: f"{f[8:10]}/{f[5:7]}/{f[:4]}" if f else ""


def caso_sql(c, x):
    """Caso de uso de una sentencia SQL de ALG: qué hace hoy y cómo tiene que resolverse en ALG CORE."""
    a = x["aud"]
    usu = x["usuarios"] if isinstance(x["usuarios"], str) else f"{x['usuarios']} usuarios habilitados"
    if x["usuarios_lista"] and not isinstance(x["usuarios"], str):
        usu += " (" + ", ".join(t.title() for t in x["usuarios_lista"]) + ("…" if x["usuarios"] > len(x["usuarios_lista"]) else "") + ")"
    hist = (f"Auditoría de ALG: {a['alta']} alta, {a['modif']} modificaciones y {a['baja']} bajas de la sentencia; última el {_DMY(a['ult'])}, "
            f"por {', '.join(t.title() for t in a['quien'])}." if a else
            "Sin altas ni modificaciones en la auditoría exportada (llega hasta el 03/02/2026).")
    n = (a["alta"] + a["modif"]) if a else 0
    nu = 300 if isinstance(x["usuarios"], str) else x["usuarios"]
    prio = "Alta" if n >= 10 or nu >= 20 else "Media" if n >= 3 or nu >= 5 else "Baja"
    if x["tipo"] == "Consulta":
        res = "ALG CORE ofrece una consulta o reporte con los mismos datos y filtros, sin escribir SQL, y solo la ven los usuarios con permiso."
    elif x["tipo"] == "Cambio de parámetro":
        res = "El parámetro se cambia desde la configuración de ALG CORE, con permiso y registro en la auditoría, sin ejecutar SQL sobre la base."
    else:
        res = ("La corrección se resuelve con una función de ALG CORE (o un proceso aprobado por Sistemas), con permiso, validaciones y registro "
               "en la auditoría, sin ejecutar SQL sobre la base.")
    det = (f"Hoy se hace en ALG con la sentencia SQL {x['codigo']} ({x['tipo'].lower()}). Tablas: {', '.join(x['tablas']) or '-'}. {usu}. {hist} "
           "Definir con el usuario clave si sigue haciendo falta y cómo se resuelve en ALG CORE.")
    return dict(negocio=c["negocio"], n0=c["n0"], id=c["id"], n1=c["n1"], accion="Sentencia SQL de ALG", resp=c["lider"], tipo="V",
                prio=prio, vol=0, ev=("clsSentenciaSQLDS | " + hist) if a else "Sentencia SQL de ALG (sin cambios en la auditoría)",
                tabs=" ".join(x["tablas"]), cu=f"CU-{c['id']}-SQL-{x['codigo']}", clase="Puntual",
                variables=", ".join(x["parametros"]) or "-", escenario=f"{x['codigo']} · {x['titulo']} ({x['tipo']})",
                detalle=det, resultado=res, v0=True, sql=_CTRL.sub("", x["sql"]))


ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(ROOT, "Tablas_DB")
HOY = datetime.date.today().strftime("%d/%m/%Y")
csv.field_size_limit(10**8)

# ----------------------------------------------------------------- estilos (identidad TH)
VERDE, VERDE_OSC, CREMA, GRIS, GRIS_CL = "009974", "02543E", "F7F8E5", "636566", "939598"
AMARILLO, ROJO, TEAL = "FCBA4D", "E45D46", "44BAB8"
F = "Arial"
H_FONT = Font(name=F, bold=True, color="FFFFFF", size=10)
H_FILL = PatternFill("solid", fgColor=VERDE)
B_FONT = Font(name=F, size=9, color="000000")
T_FONT = Font(name=F, bold=True, size=14, color=VERDE_OSC)
S_FONT = Font(name=F, bold=True, size=11, color=VERDE_OSC)
ALT = PatternFill("solid", fgColor=CREMA)
INP = PatternFill("solid", fgColor="FFF6D9")
THIN = Side(style="thin", color=GRIS_CL)
BRD = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")


def tabla(ws, headers, rows, widths=None, r0=1, zebra=True, input_cols=()):
    for j, h in enumerate(headers, 1):
        c = ws.cell(row=r0, column=j, value=h)
        c.font, c.fill, c.alignment, c.border = H_FONT, H_FILL, Alignment(wrap_text=True, vertical="center"), BRD
    for i, row in enumerate(rows, r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.font, c.alignment, c.border = B_FONT, WRAP, BRD
            if j in input_cols:
                c.fill = INP
            elif zebra and (i - r0) % 2 == 0:
                c.fill = ALT
    if widths:
        for j, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = ws.cell(row=r0 + 1, column=1)
    if rows:
        ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(headers))}{r0 + len(rows)}"
    ws.row_dimensions[r0].height = 32


def fcsv(t):
    c = [x for x in glob.glob(os.path.join(TAB, t + "_*.csv")) if os.path.basename(x)[len(t) + 1].isdigit()]
    return c[0].replace("\\", "/") if c else None


con = duckdb.connect()


def q(sql):
    return con.execute(sql).fetchall()


def rd(t, cols="*", where=""):
    p = fcsv(t)
    if not p:
        return []
    return q(f"select {cols} from read_csv('{p}', header=true, all_varchar=true, ignore_errors=true) {where}")


def s(x):
    return "" if x is None else str(x).strip()

# ----------------------------------------------------------------- 1. CalendarioFINAL
wb_src = openpyxl.load_workbook(os.path.join(ROOT, "ALG CORE - Catálogo de Casos de Uso V2.xlsx"), data_only=True)
cal = []
for r in wb_src["CalendarioFINAL"].iter_rows(min_row=4, values_only=True):
    if r[4] is None:
        continue
    cal.append(dict(orden=r[0], negocio=s(r[1]), lider=K.USUARIOS_CLAVE.get(s(r[4]), s(r[2])), n0=s(r[3]), id=s(r[4]), n1=s(r[5]), dias=r[6]))
cal += K.TRANSVERSALES
cal_by_id = {c["id"]: c for c in cal}
faltan = [c["id"] for c in cal if c["id"] not in K.P]
if faltan:
    print("AVISO: procesos sin casuística:", faltan)

# ----------------------------------------------------------------- 2. Auditoría resumida
aud = []
with open(os.path.join(ROOT, "datos", "auditoria_resumen.csv"), encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        for k in list(r):
            if k.startswith("n_"):
                r[k] = int(r[k] or 0)
        aud.append(r)
ANIOS = sorted(int(k[2:]) for k in aud[0] if re.fullmatch(r"n_\d{4}", k))


def match(pat, r):
    partes = (pat.split("|") + ["*", "*"])[:3]
    cl, ac, tc = partes
    if cl.endswith("*"):
        if not r["clase"].startswith(cl[:-1]):
            return False
    elif r["clase"] != cl:
        return False
    if ac != "*" and r["accion"] != ac:
        return False
    if tc != "*":
        if ":" in tc:
            cv, cod = tc.split(":", 1)
            if r["cv"] != cv or r["tipocomp"] != cod:
                return False
        elif r["tipocomp"] != tc:
            return False
    return True


def evidencia(pats):
    rows = [r for r in aud if any(match(p, r) for p in pats)] if pats else []
    tot = {a: sum(r[f"n_{a}"] for r in rows) for a in ANIOS}
    us = Counter()
    for r in rows:
        for m in re.finditer(r"([^,(]+?) \((\d+)\)", r["usuarios_top"] or ""):
            us[m.group(1).strip()] += int(m.group(2))
    return rows, tot, us


def prioridad(v):
    if v >= 5000:
        return "Alta"
    if v >= 500:
        return "Media"
    if v > 0:
        return "Baja"
    return "Sin evidencia ALG"

# ----------------------------------------------------------------- 3. Pairwise
def pairwise(var):
    dims = [(k, v) for k, v in var.items() if v]
    if not dims:
        return [{}]
    if len(dims) == 1:
        return [{dims[0][0]: x} for x in dims[0][1]]
    idx = [range(len(v)) for _, v in dims]
    pend = set()
    for i, j in itertools.combinations(range(len(dims)), 2):
        for a in idx[i]:
            for b in idx[j]:
                pend.add((i, a, j, b))
    cand = list(itertools.product(*idx))
    out = []
    while pend:
        best, bc = None, -1
        for c in cand:
            n = sum(1 for i, j in itertools.combinations(range(len(dims)), 2) if (i, c[i], j, c[j]) in pend)
            if n > bc:
                best, bc = c, n
        out.append(best)
        for i, j in itertools.combinations(range(len(dims)), 2):
            pend.discard((i, best[i], j, best[j]))
    return [{dims[k][0]: dims[k][1][v] for k, v in enumerate(c)} for c in out]

# ----------------------------------------------------------------- 4. Catálogo de casos
DP_X_NEG = {"Granos": "DP-01, DP-20, DP-21, DP-22, DP-30", "Granos e Insumos (Logística)": "DP-01, DP-21, DP-23",
            "Insumos": "DP-01, DP-02, DP-03, DP-10, DP-11, DP-12", "Combustible": "DP-01, DP-13",
            "Compras Generales": "DP-04", "SS.AA.": "DP-50, DP-51, DP-11", "Créditos y Finanzas": "DP-01, DP-02, DP-40",
            "Impuestos": "DP-01, DP-02, DP-05, DP-06", "Contabilidad": "-", "RR.HH.": "-", "Transversal": "DP-90"}

# Script v0: escenarios combinatorios por acción según prioridad (el resto queda para v1)
TOPE_V0 = {"Alta": 10, "Media": 5, "Baja": 1, "Sin evidencia ALG": 1}
catalogo, procesos, ev_n1 = [], [], defaultdict(set)
for c in sorted(cal, key=lambda c: (c["orden"], [int(x) if x.isdigit() else 0 for x in re.split(r"\.", c["id"])])):
    acciones = K.P.get(c["id"], [])
    n_cu = n_v0 = 0
    tot_p = Counter()
    us_p = Counter()
    tx_p, tabs_p = [], []
    for ia, a in enumerate(acciones, 1):
        rows, tot, us = evidencia(a["ev"])
        for r in rows:
            ev_n1[(r["clase"], r["accion"], r["cv"], r["tipocomp"])].add(c["id"])
        for k, v in tot.items():
            tot_p[k] += v
        us_p.update(us)
        v25 = tot.get(2025, 0)
        prio = prioridad(v25)
        tx_p += a["ev"]
        tabs_p += a["tab"]
        ev_txt = "; ".join(a["ev"]) if a["ev"] else "Sin transacción registrada en auditoría ALG"
        base = dict(negocio=c["negocio"], n0=c["n0"], id=c["id"], n1=c["n1"], accion=a["nombre"], resp=c["lider"],
                    tipo=a["tipo"], prio=prio, vol=v25, ev=ev_txt, tabs=", ".join(a["tab"]))
        esc = []
        combos = pairwise(a["var"])
        for k, combo in enumerate(combos):
            efectos = [K.EFECTOS[v] for v in combo.values() if v in K.EFECTOS]
            esc.append(dict(clase="Combinatorio", variables=", ".join(combo.keys()) or "-",
                            escenario=" | ".join(combo.values()) or a["nombre"],
                            detalle="; ".join(f"{d}: {v}" for d, v in combo.items()) or "Caso base",
                            resultado=(a["res"] + (" " + " ".join(efectos) if efectos else "")).strip(),
                            v0=k < TOPE_V0.get(prio, 1)))
        for e, d, r_ in a["fijos"]:
            esc.append(dict(clase="Puntual", variables="-", escenario=e, detalle=d, resultado=r_, v0=prio in ("Alta", "Media")))
        negs = list(a["neg"]) + [tuple(x.format(doc=a["nombre"].lower()) for x in K.NEG_STD[n]) for n in a["neg_std"]]
        for e, d, r_ in negs:
            esc.append(dict(clase="Negativo / control", variables="-", escenario=e, detalle=d, resultado=r_, v0=prio == "Alta"))
        for k, e in enumerate(esc, 1):
            cu_id = f"CU-{c['id']}-{ia:02d}-{k:03d}"
            catalogo.append(dict(base, cu=cu_id, **e))
            n_cu += 1
            n_v0 += e["v0"]
    por_cu = {x["cu"]: x for x in catalogo}
    for k, x in enumerate(UC_X_N1.get(c["id"], []), 1):
        ref = next((por_cu[r] for r in x["ref"] if r in por_cu), None)
        catalogo.append(dict(negocio=c["negocio"], n0=c["n0"], id=c["id"], n1=c["n1"], accion=x["accion"], resp=c["lider"], tipo="V",
                             prio=ref["prio"] if ref else prioridad(tot_p.get(2025, 0)), vol=ref["vol"] if ref else 0,
                             ev=ref["ev"] if ref else "Pedido de usuario clave", tabs=ref["tabs"] if ref else "",
                             cu=f"CU-{c['id']}-UC-{k:03d}", clase="Puntual", variables=x["variables"] or "-", escenario=x["escenario"],
                             detalle=x["detalle"], resultado=x["resultado"], v0=True))
        n_cu += 1
        n_v0 += 1
    for x in SQL_X_N1.get(c["id"], []):
        catalogo.append(caso_sql(c, x))
        n_cu += 1
        n_v0 += 1
    obs = []
    if SQL_X_N1.get(c["id"]):
        obs.append(f"Incluye {len(SQL_X_N1[c['id']])} sentencias SQL a medida de ALG (CU-{c['id']}-SQL-…).")
    if UC_X_N1.get(c["id"]):
        obs.append(f"Incluye {len(UC_X_N1[c['id']])} casos pedidos por usuarios clave (CU-{c['id']}-UC-…).")
    if not acciones:
        obs.append("Sin casuística definida")
    if tot_p.get(2025, 0) == 0:
        obs.append("Sin transacciones en la auditoría de ALG: proceso fuera del sistema o en otra herramienta. Validar con el usuario clave.")
    procesos.append(dict(c, acciones="\n".join(f"{i}. {a['nombre']}" for i, a in enumerate(acciones, 1)), n_cu=n_cu, n_v0=n_v0,
                         v24=tot_p.get(2024, 0), v25=tot_p.get(2025, 0), prio=prioridad(tot_p.get(2025, 0)),
                         usuarios=", ".join(f"{u} ({n:,})".replace(",", ".") for u, n in us_p.most_common(6)),
                         tx="; ".join(dict.fromkeys(tx_p)), tabs=", ".join(dict.fromkeys(tabs_p)), obs=" ".join(obs)))
# Alcance: el circuito de producción (Siembras Asociadas) queda visible pero fuera del plan de pruebas por defecto;
# las operaciones de estación de servicio (EESS) de Combustible las confirma o descarta el usuario.
RE_EESS = re.compile(r"\bEESS\b|estaci[oó]n de servicio|playa|surtidor|despacho", re.I)
for x in catalogo:
    if x["negocio"] == "SS.AA.":
        x["alcance"] = "Fuera de alcance por defecto"
    elif x["negocio"] == "Combustible" and RE_EESS.search(" ".join([x["n1"], x["accion"], x["escenario"], x["detalle"]])):
        x["alcance"] = "A confirmar por el usuario"
    else:
        x["alcance"] = "En alcance"
print("casos de uso:", len(catalogo), "| en v0:", sum(x["v0"] for x in catalogo), "| procesos:", len(procesos))

# ----------------------------------------------------------------- 5. Maestros y usos
DESDE = "DATE '2024-07-01'"
cv_desc = {(s(r[0]), s(r[1])): r for r in rd("comprobantes_cv", "ccv_compra_venta, ccv_codigo, ccv_descripcion, ccv_afecta_stock, ccv_tipo_operacion, ccv_pide_cta_y_orden, ccv_genera_canje, ccv_factura_iva")}
te_desc = {s(r[0]): r for r in rd("comp_tesoreria", "cte_codigo, cte_descripcion, cte_registra_contabilidad")}


def desc_tx(r):
    if r["clase"] == "clsHistoricoCompCVDS" and r["tipocomp"]:
        d = cv_desc.get((r["cv"], r["tipocomp"]))
        return s(d[2]) if d else ""
    if r["clase"] == "clsHistoricoTesoreriaDS" and r["tipocomp"]:
        d = te_desc.get(r["tipocomp"])
        return s(d[1]) if d else ""
    return ""


def uso(tabla_, sql_cols, fecha, group):
    p = fcsv(tabla_)
    if not p:
        return {}
    rows = q(f"select {group}, count(*) from read_csv('{p}', header=true, all_varchar=true, ignore_errors=true) "
             f"where try_cast({fecha} as date) >= {DESDE} group by all")
    return {tuple(s(x) for x in r[:-1]): r[-1] for r in rows}

u_cv = uso("historico_comp_cv", "", "hcv_fecha", "hcv_compra_venta, hcv_codigo_comp_cv")
u_te = uso("historico_c_tesoreria", "", "hte_fecha_comprobante", "hte_codigo_comprobante")
u_cco = uso("comprobantes_contratos", "", "cco_fecha_proceso", "cco_tipo_contrato, cco_tipo_comp_interno, cco_definicion")
u_cck = uso("movimientos_cc_kilos", "", "mke_fecha", "mke_codigo_comprobante")
u_ccm = uso("historico_comp_campo", "", "hcm_fecha", "hcm_cod_comprobante")
u_cpl = uso("movimientos_plantas", "", "mpl_fecha", "mpl_codigo_comprobante")
u_cond = uso("historico_comp_cv", "", "hcv_fecha", "coalesce(nullif(trim(hcv_condicion_compra),''), trim(hcv_condicion_venta))")
u_mp = uso("historico_c_tesoreria_pagos", "", "htp_fecha_comp_tesoreria", "htp_medio_pago")
u_esp = uso("movimientos_cc_kilos", "", "mke_fecha", "mke_especie")
u_pla = uso("ingresos_plantas", "", "ipl_fecha_hora", "ipl_planta")
u_reg = uso("retenciones_percepciones", "", "rpe_fecha_emision", "rpe_codigo_regimen")
u_mon = uso("historico_comp_cv", "", "hcv_fecha", "hcv_moneda_original")
u_neg_ct = {}

# N1 por comprobante (desde los patrones de evidencia)
n1_por_comp = defaultdict(set)
for pid, acciones in K.P.items():
    for a in acciones:
        for p in a["ev"]:
            partes = (p.split("|") + ["*", "*"])[:3]
            if ":" in partes[2]:
                cvx, cod = partes[2].split(":")
                n1_por_comp[("CV", cvx, cod)].add(pid)
            elif partes[0] == "clsHistoricoTesoreriaDS" and partes[2] not in ("*", ""):
                n1_por_comp[("TES", "", partes[2])].add(pid)

comprobantes = []
for (cvx, cod), r in sorted(cv_desc.items()):
    n = u_cv.get((cvx, cod), 0)
    d = s(r[2])
    obs = "Marcado NO USAR en ALG" if "NO USAR" in d.upper() else ("Sin uso desde 07/2024: evaluar si se migra" if n == 0 else "")
    comprobantes.append(("Compra/Venta (comprobantes_cv)", cvx, cod, d,
                         f"Afecta stock: {s(r[3])} · Tipo op: {s(r[4])} · CyO: {s(r[5])} · Canje: {s(r[6])} · Factura IVA: {s(r[7])}",
                         n, ", ".join(sorted(n1_por_comp.get(("CV", cvx, cod), []))), obs))
for cod, r in sorted(te_desc.items()):
    n = u_te.get((cod,), 0)
    comprobantes.append(("Tesorería (comp_tesoreria)", "", cod, s(r[1]), f"Registra contabilidad: {s(r[2])}", n,
                         ", ".join(sorted(n1_por_comp.get(("TES", "", cod), []))), "" if n else "Sin uso desde 07/2024: evaluar si se migra"))
for r in rd("tipos_comp_contratos", "tco_tipo_contrato, tco_codigo, tco_definicion, tco_descripcion"):
    n = u_cco.get((s(r[0]), s(r[1]), s(r[2])), 0)
    d = s(r[3])
    comprobantes.append(("Contratos de granos (tipos_comp_contratos)", s(r[0]), f"{s(r[1])}-{s(r[2])}", d, "", n,
                         "2.06" if s(r[0]) == "C" else "5.02", "Marcado NO USAR en ALG" if "NO USAR" in d.upper() else ("" if n else "Sin uso desde 07/2024")))
for r in rd("comprobantes_cc_kilos", "cck_codigo_comprobante, cck_descripcion, cck_tipo_movimiento"):
    n = u_cck.get((s(r[0]),), 0)
    comprobantes.append(("Cuenta corriente de kilos (comprobantes_cc_kilos)", "", s(r[0]), s(r[1]), f"Movimiento: {s(r[2])}", n, "2.01, 2.10, 4.02, 16.13", "" if n else "Sin uso desde 07/2024"))
for r in rd("comprobantes_campos", "ccm_cod_comprobante, ccm_descripcion, ccm_tipo_comprobante"):
    n = u_ccm.get((s(r[0]),), 0)
    comprobantes.append(("SS.AA. campo (comprobantes_campos)", "", s(r[0]), s(r[1]), f"Tipo: {s(r[2])}", n, "16.03, 16.07, 16.08, 16.11", "" if n else "Sin uso desde 07/2024"))
for r in rd("comprobantes_plantas", "cpl_codigo_comprobante, cpl_descripcion, cpl_tipo_movimiento"):
    n = u_cpl.get((s(r[0]),), 0)
    comprobantes.append(("Plantas (comprobantes_plantas)", "", s(r[0]), s(r[1]), f"Movimiento: {s(r[2])}", n, "4.01, 4.02", "" if n else "Sin uso desde 07/2024"))

# Variables
variables = []
def addv(dim, fuente, rows, usos=None, nota=lambda r: ""):
    for r in rows:
        cod = s(r[0])
        variables.append((dim, cod, s(r[1]), fuente, (usos or {}).get((cod,), "") if usos is not None else "", nota(r)))
addv("Moneda", "monedas", rd("monedas", "mon_moneda, mon_descripcion"), u_mon)
addv("Condición de compra/venta", "condiciones_compra", rd("condiciones_compra", "coc_codigo, coc_descripcion, coc_es_canje, coc_inactivo"), u_cond,
     lambda r: ("Canje " if s(r[2]) == "Sí" else "") + ("INACTIVA" if s(r[3]) == "Sí" else ""))
addv("Medio de pago", "medios_de_pago", rd("medios_de_pago", "mep_medio, mep_descripcion, mep_moneda, mep_inactivo"), u_mp,
     lambda r: f"Moneda {s(r[2])}" + (" · INACTIVO" if s(r[3]) == "Sí" else ""))
addv("Tipo de negocio (granos)", "tipos_negocio", rd("tipos_negocio", "tne_codigo, tne_descripcion, tne_a_fijar, tne_canje"), None,
     lambda r: ("A fijar " if s(r[2]) == "Sí" else "") + ("Canje" if s(r[3]) == "Sí" else ""))
addv("Tipo de venta / mov. CC kilos", "comprobantes_cc_kilos", rd("comprobantes_cc_kilos", "cck_codigo_comprobante, cck_descripcion, cck_tipo_movimiento"), u_cck, lambda r: s(r[2]))
addv("Tipo de operación (insumos)", "tipos_operaciones", rd("tipos_operaciones", "top_codigo, top_descripcion"))
addv("Tipo de operación (cereales)", "tipos_operaciones_cereales", rd("tipos_operaciones_cereales", "toc_codigo, toc_descripcion"))
addv("Circuito", "circuitos_compra_venta", rd("circuitos_compra_venta", "cir_compra_venta || '-' || cir_codigo, cir_descripcion"))
addv("Categoría IVA", "categorias_iva", rd("categorias_iva", "iva_categoria, iva_descripcion, iva_tipo_factura, iva_inactivo"), None,
     lambda r: f"Factura {s(r[2])}" + (" · INACTIVA" if s(r[3]) == "Sí" else ""))
addv("Tipo de cuenta corriente", "tipos_de_ctas_ctes", rd("tipos_de_ctas_ctes", "tcc_tipo, tcc_descripcion, tcc_inactivo"), None, lambda r: "INACTIVA" if s(r[2]) == "Sí" else "")
addv("Tipo de entidad", "tipos_entidades", rd("tipos_entidades", "ten_tipo, ten_descripcion"))
addv("Rubro de artículo", "rubros_articulos", rd("rubros_articulos", "rar_codigo, rar_descripcion"))
addv("Tipo de artículo", "tipos_articulos", rd("tipos_articulos", "tar_codigo, tar_descripcion"))
addv("Especie (uso en CC kilos)", "movimientos_cc_kilos", sorted(([k[0], k[0]] for k in u_esp if k[0]), key=lambda x: -u_esp[(x[0],)]), u_esp)
addv("Planta", "plantas", rd("plantas", "pla_planta, pla_descripcion, pla_inactivo, pla_terceros"), u_pla,
     lambda r: ("INACTIVA " if s(r[2]) == "Sí" else "") + ("Terceros" if s(r[3]) == "Sí" else ""))
addv("Sucursal", "sucursales", rd("sucursales", "suc_codigo, suc_descripcion, suc_activa"), None, lambda r: "" if s(r[2]) == "Sí" else "INACTIVA")
addv("Tipo de stock planta", "tipos_stock_plantas", rd("tipos_stock_plantas", "tsp_codigo, tsp_descripcion"))
addv("Impuesto", "impuestos", rd("impuestos", "imp_codigo_impuesto, imp_descripcion"))
addv("Régimen de retención/percepción", "impuestos_regimenes", rd("impuestos_regimenes", "rgi_codigo_regimen, rgi_descripcion, rgi_tipo_operacion, rgi_habilitado"), u_reg,
     lambda r: f"{s(r[2])}" + ("" if s(r[3]) == "Sí" else " · NO habilitado"))
addv("Lista de precios", "lista_precios", rd("lista_precios", "lpc_codigo, lpc_descripcion, lpc_moneda"), None, lambda r: f"Moneda {s(r[2])}")
addv("Tipo de interés", "tipos_interes", rd("tipos_interes", "tin_codigo, tin_descripcion, tin_inactivo"), None, lambda r: "INACTIVO" if s(r[2]) == "Sí" else "")

# Tablas
MODULOS = [("historico_1116|imputacion_1116|liquidaciones_finales|comprobantes_contratos|aplicaciones|analisis|cartas_de_porte|ingresos_plantas|movimientos_plantas|tickets|cabecera_|movimientos_cc_kilos|canjes|pedidos_cupos|interfaz_entregadores|parametros_gastos|plantas|tabla_humedad|camaras|mercados|mat_|pasaje_kilos|confirm|reportes_cc_kilos|reportes_posicion|puntos_ingreso|lugares_descarga|codigos_liquidacion|primas|almacenaje|gastos|rubros_analisis|laboratorios", "Granos"),
           ("pedidos_flete|tarifas|valores_tarifas|condiciones_flete|turnos|vueltas|tipos_camion|puntos_logisticos|comprobante_ajuste_viajes|cambios_destinos", "Logística"),
           ("historico_comp_cv|articulos|stock|lista_precios|rubros_articulos|subrubros_articulos|tipos_articulos|surtidores|transacciones_senasa|operaciones_senasa|principios_activos|biotecnolog|informacion_biotec|recibos_mercaderia|resmas|comprobantes_cv|condiciones_compra|circuitos|ins_cont|numeros_onu|codigos_articulos", "Insumos / Combustible"),
           ("historico_c_tesoreria|comp_tesoreria|medios_de_pago|bancos|cheq|resumen_bancario|operaciones_bancarias|cajas|caja_|planillas_de_caja|movimientos_ctas_ctes|resumen_cta_cte|intereses|tipos_interes|cf_|monedas|lineas_de_credito|carpetas|tipo_documentacion|metodos_entrega|liquidacion_gastos|tipos_de_ctas", "Créditos y Finanzas"),
           ("asientos|agrupaciones_contables|centros_costos|subrubros_cuentas|reportes_balances|reportes_centros|importacion_asientos|importacion_resumen|indices_actualizacion|conceptos_contratos_cuentas", "Contabilidad"),
           ("libros_iva|retenciones|impuestos|regimenes|alicuotas|categorias|padron|agrupaciones_fiscales|comprobantes_fiscales|tipos_de_documento|tipos_actividad_afip|nomenclador", "Impuestos"),
           ("campos|actividades|sociedades|historico_comp_campo|comprobantes_campos|planillas_cosecha|silo_campo|clasificaciones", "SS.AA. / Campos"),
           ("usuarios|grupos|roles|menu|sentencias_sql|scripts|tablas|parametros_internos|version_producto|seed_results|transacciones_auditoria|impresoras|literal_si|talonarios", "Sistema / Seguridad"),
           ("productores|clientes_proveedores|codigos_postales|localidades|provincias|zonas|regiones|sucursales|tipos_entidades|procedencias", "Maestros comunes")]
tab_n1 = defaultdict(set)
for pid, acciones in K.P.items():
    for a in acciones:
        for t in a["tab"]:
            tab_n1[t].add(pid)
tablas = []
for p in sorted(glob.glob(os.path.join(TAB, "*.csv"))):
    nom = re.sub(r"_(\d{2}-\d{2}-\d{4}-\d{4}|\d{12})\.csv$", "", os.path.basename(p))
    with open(p, encoding="utf-8", errors="replace") as fh:
        hdr = fh.readline().strip().replace('"', "").split(",")
    mod = next((m for pat, m in MODULOS if re.search(pat, nom)), "Otros")
    tablas.append((nom, mod, round(os.path.getsize(p) / 1048576, 2), len(hdr), ", ".join(hdr)[:900], ", ".join(sorted(tab_n1.get(nom, [])))))

# Transacciones ALG (catálogo de la auditoría)
transacciones = []
for r in sorted(aud, key=lambda r: -(r.get("n_2025", 0) + r.get("n_2024", 0))):
    key = (r["clase"], r["accion"], r["cv"], r["tipocomp"])
    n1s = ", ".join(sorted(ev_n1.get(key, [])))
    transacciones.append([r["clase"], r["accion"], r["cv"], r["tipocomp"], desc_tx(r)] + [r[f"n_{a}"] for a in ANIOS] +
                         [r["n_total"], r["primer_uso"], r["ultimo_uso"], r["n_usuarios_2024_26"], r["usuarios_top"], n1s or "Sin mapear", r["ejemplo"][:200]])

# ----------------------------------------------------------------- 6. Hallazgos
def fmt(n):
    return f"{n:,}".replace(",", ".")
NO_NEG = ("Login", "Logout", "clsConsultasCerealesDS")
neg_rows = [r for r in aud if r["clase"].startswith("cls") and not r["clase"].startswith(NO_NEG)]
tot25 = sum(r.get("n_2025", 0) for r in neg_rows)
mapeado25 = sum(r.get("n_2025", 0) for r in neg_rows if (r["clase"], r["accion"], r["cv"], r["tipocomp"]) in ev_n1)
sin_map = sorted([r for r in aud if (r["clase"], r["accion"], r["cv"], r["tipocomp"]) not in ev_n1 and r["clase"].startswith("cls")],
                 key=lambda r: -r.get("n_2025", 0))[:15]
sin_ev = [p for p in procesos if p["v25"] == 0]
comp_sin_uso = sum(1 for c in comprobantes if c[0].startswith("Compra/Venta") and c[5] == 0)
comp_cv_tot = sum(1 for c in comprobantes if c[0].startswith("Compra/Venta"))
fallidos = sum(r.get("n_2025", 0) for r in aud if r["clase"].startswith("Login - "))
nombres_tablas = {t[0] for t in tablas}
faltantes = [t for t in ["contratos", "cuentas", "depositos", "especies", "ejercicios", "empresas", "cuentas_bancarias", "cheques", "comisiones", "especies_cosechas"] if t not in nombres_tablas]
ultimo = max(r["ultimo_uso"] for r in aud)
hallazgos = [
 ("Cobertura", f"Las transacciones de negocio de 2025 (clases cls*, sin login/logout ni consultas de API) vinculadas a algún proceso del catálogo cubren el {mapeado25 / tot25:.1%} del volumen ({fmt(mapeado25)} de {fmt(tot25)} registros). Lo no cubierto figura en la hoja Transacciones ALG con 'Sin mapear'.", "Revisar con los usuarios clave las clases 'Sin mapear' de mayor volumen."),
 ("Procesos sin evidencia en ALG", f"{len(sin_ev)} procesos N1 no tienen transacciones en la auditoría: " + ", ".join(f"{p['id']} {p['n1']}" for p in sin_ev) + ".", "Confirmar si se hacen fuera del sistema (planillas, otro software) y si el nuevo ERP debe cubrirlos."),
 ("Integraciones de alto volumen", "La clase clsConsultasCerealesDS (consultas del portal o API SiloHub) registra más de 1,9 millones de llamadas en 2025; la interfaz de entregadores (CPE) suma unas 200.000 altas y modificaciones; también se usan COT/ARBA, WSLPG/AFIP, SENASA, Interbanking, E-Cheq y la interfaz con el proveedor de combustible.", "Incluir las integraciones como alcance explícito del nuevo ERP (proceso T.03), con pruebas de volumen y de contingencia."),
 ("Actualización masiva de maestros", "clsProductorDS (Modif) y clsClienteProveedorDS (Modif) suman más de 900.000 modificaciones por año, casi todas de usuarios de Impuestos: es la importación de padrones que reescribe la ficha de la entidad.", "En el nuevo ERP, separar padrones (tabla con vigencia por CUIT) de la ficha maestra, para no reescribir el maestro."),
 ("Seguridad", f"En 2025 hubo {fmt(fallidos)} eventos de clave errónea, usuario bloqueado o no habilitado. Usuarios de servicio (AUTOMATIZACION, SILOHUB, ALGORITMO, DESATENDIDO) operan con login propio.", "Definir la matriz de roles y la segregación de funciones (T.01) y la política para usuarios robot."),
 ("Comprobantes sin uso", f"{comp_sin_uso} de {comp_cv_tot} códigos de comprobantes de compra/venta no se usan desde 07/2024 y varios códigos de contratos están marcados 'NO USAR'.", "No migrarlos como tipos de comprobante del nuevo ERP (hoja Comprobantes ALG, columna Observación)."),
 ("Proliferación de comprobantes por sucursal", "Tesorería tiene un código de comprobante por sucursal (TFxx transferencias, OPxx gastos, RIxx recibos), además de variantes por circuito (FAG*, NCR*, NDE*).", "En el nuevo ERP, modelar sucursal, punto de venta y circuito como atributos y no como tipos de comprobante distintos."),
 ("Calendario: Nivel 0 de Créditos y Finanzas", "En CalendarioFINAL, para Créditos y Finanzas la columna Nivel 0 no coincide con el Nivel 1 de su fila (por ejemplo, 19.01 'Planif. Financiera' tiene Nivel 0 'ABM Cuentas Corrientes'). Parece un corrimiento de filas.", "Corregir el Nivel 0 en el catálogo fuente."),
 ("Exportación de tablas incompleta", "Faltan tablas maestras clave en Tablas_DB: " + ", ".join(faltantes) + ". Sin ellas no se pueden analizar contratos (cabecera), plan de cuentas ni depósitos.", "Solicitar la exportación de esas tablas para la próxima versión."),
 ("Corte de la auditoría", f"El último registro de transacciones_auditoria es del {ultimo}, aunque la exportación es del 03/12/2026.", "Verificar si la auditoría dejó de grabarse o se depura, y volver a exportarla."),
 ("Clases sin mapear de mayor volumen", "; ".join(f"{r['clase']} ({r['accion'] or '-'}{'/' + r['tipocomp'] if r['tipocomp'] else ''}): {fmt(r.get('n_2025', 0))}" for r in sin_map[:10]), "Asignar estas clases a un proceso N1 o confirmar que no requieren casos de uso."),
]

# =================================================================== WORKBOOK 1: BASE CU
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Léeme"
ws.sheet_view.showGridLines = False
ws["A1"] = "ALG CORE - Base de Casos de Uso v1"
ws["A1"].font = T_FONT
ws["A2"] = f"Tomás Hnos. y Cía. S.A. · Implementación del nuevo ERP · Generado el {HOY}"
ws["A2"].font = Font(name=F, size=10, color=GRIS)
txt = [
 ("Objetivo", "Base de casos de uso (CU) para relevar y probar el nuevo ERP. Parte de los 97 procesos Nivel 1 de la hoja CalendarioFINAL y los detalla con la casuística real de ALG."),
 ("Fuentes", "1) ALG CORE - Catálogo de Casos de Uso V2.xlsx (CalendarioFINAL y formato de 'Ej Catálogo de CU'). "
             "2) transacciones_auditoria (20,1 millones de registros 2019-2026): qué transacciones se ejecutan, cuántas veces y quién. "
             "3) Otras 347 tablas exportadas de ALG: maestros (comprobantes, condiciones, monedas, medios de pago, tipos de negocio, regímenes, plantas) y uso real desde 07/2024."),
 ("Cómo se arma cada CU", "Cada proceso N1 se abre en acciones o funcionalidades. Cada acción tiene variables con los valores que existen en ALG. Los escenarios combinatorios se generan de a pares (pairwise): cada combinación de dos valores aparece al menos una vez, con muchos menos casos que el producto completo. "
             "Se agregan escenarios puntuales y negativos o de control (permisos, períodos cerrados, anulaciones, AFIP, crédito, stock)."),
 ("Alcance", "En alcance por defecto. 'Fuera de alcance por defecto': circuito de producción de Siembras Asociadas, visible pero fuera del plan de pruebas hasta que se confirme (hay que controlar el punto de cruce con la facturación). 'A confirmar por el usuario': operaciones de estación de servicio (EESS) de Combustible."),
 ("Qué no contempla", "Consultas y reportes armados a medida fuera de las sentencias SQL de ALG (salvo los que pidió un usuario clave), cambios de parámetros del sistema más allá de la parametrización general, la liquidación de comisiones como proceso propio y la modificación o anulación manual de asientos. Si hacen falta, se agregan como casos nuevos."),
 ("Prioridad", "Sale del volumen 2025 en la auditoría de ALG para las transacciones de la acción: Alta ≥ 5.000/año, Media ≥ 500, Baja < 500, 'Sin evidencia ALG' = no hay transacciones (validar con el usuario clave)."),
 ("Tipo H / V", "V = prueba vertical (la funcionalidad dentro del proceso). H = horizontal o integrada (ciclo de punta a punta entre procesos): ver 'ALG CORE - Script de Prueba v0.xlsx', hoja E2E."),
 ("Hojas", "Resumen · Procesos N1 · Catálogo CU · Transacciones ALG · Comprobantes ALG · Variables · Tablas ALG · Hallazgos"),
 ("Sentencias SQL de ALG", "Los CU-<proceso>-SQL-<código> son las sentencias SQL a medida que hoy se ejecutan en ALG (consultas, cambios de parámetros y correcciones de datos). El detalle dice qué tablas toca, quién la puede usar y su historial en la auditoría (registros clsSentenciaSQLDS); la columna Sentencia SQL trae el texto. Prioridad: Alta con 10 o más altas y modificaciones o 20 o más usuarios habilitados; Media con 3 o más o 5 o más usuarios; si no, Baja."),
 ("Casos de usuarios clave", "Los CU-<proceso>-UC-001, 002… salen de las planillas que cargaron los usuarios clave (carpeta Key User - Usuarios Claves) y que el catálogo no tenía o cubría en parte. El Detalle del caso dice quién lo pidió, en qué fila y a qué caso amplía. Entran todos en el Script de Prueba."),
 ("Para los usuarios clave", "En 'Catálogo CU', completar 'Validación usuario clave' (Validado / Modificar / No aplica / Agregar caso) y 'Observaciones'. Los casos nuevos se agregan copiando una fila y usando el siguiente número de CU."),
 ("Regenerar", "Los scripts de la carpeta 'scripts' regeneran estos archivos con una nueva exportación de ALG: 01_resumir_auditoria.py y luego 02_generar_base_cu.py. La casuística se edita en scripts/casuistica.py."),
]
for i, (k, v) in enumerate(txt, 4):
    ws.cell(row=i, column=1, value=k).font = S_FONT
    c = ws.cell(row=i, column=2, value=v)
    c.font, c.alignment = Font(name=F, size=10), WRAP
    ws.row_dimensions[i].height = max(30, 15 * (len(v) // 110 + 1))
ws.column_dimensions["A"].width = 24
ws.column_dimensions["B"].width = 130

# Catálogo CU (se escribe antes que el Resumen porque el Resumen lo referencia)
ws_cat = wb.create_sheet("Catálogo CU")
hdr = ["ID CU", "Negocio", "Nivel 0", "id N1", "Nivel 1", "Acción / Funcionalidad", "Variables", "Escenario", "Detalle del caso",
       "Resultado esperado", "Responsable del Caso", "Tipo H / V", "Clase de caso", "Prioridad", "Vol. ALG 2025 (acción)",
       "Evidencia ALG (clase|acción|comprobante)", "Tablas ALG", "En Script v0", "Validación usuario clave", "Observaciones", "Alcance", "Sentencia SQL (ALG)"]
rows = [[x["cu"], x["negocio"], x["n0"], x["id"], x["n1"], x["accion"], x["variables"], x["escenario"], x["detalle"], x["resultado"],
         x["resp"], x["tipo"], x["clase"], x["prio"], x["vol"], x["ev"], x["tabs"], "Sí" if x["v0"] else "No", "Pendiente", "", x["alcance"], x.get("sql", "")] for x in catalogo]
tabla(ws_cat, hdr, rows, [16, 14, 22, 7, 26, 30, 22, 34, 50, 55, 22, 7, 13, 11, 10, 40, 34, 8, 14, 30, 24, 60], input_cols=(19, 20))
for i in range(2, len(rows) + 2):
    ws_cat.cell(row=i, column=15).number_format = "#,##0"
dv = DataValidation(type="list", formula1='"Pendiente,Validado,Modificar,No aplica,Agregar caso"', allow_blank=True)
ws_cat.add_data_validation(dv)
dv.add(f"S2:S{len(rows) + 1}")
for val, col in [("Alta", ROJO), ("Media", AMARILLO), ("Baja", TEAL), ("Sin evidencia ALG", GRIS_CL)]:
    ws_cat.conditional_formatting.add(f"N2:N{len(rows) + 1}", CellIsRule(operator="equal", formula=[f'"{val}"'], fill=PatternFill("solid", fgColor=col)))

# Resumen con fórmulas
ws_r = wb.create_sheet("Resumen", 1)
ws_r.sheet_view.showGridLines = False
ws_r["A1"] = "Resumen de la base de casos de uso"
ws_r["A1"].font = T_FONT
ws_r["A2"] = "Los conteos son fórmulas sobre la hoja 'Catálogo CU' y se actualizan cuando cambia el catálogo o la validación."
ws_r["A2"].font = Font(name=F, size=9, color=GRIS)
negocios = list(dict.fromkeys(c["negocio"] for c in cal))
H = ["Negocio", "Procesos N1", "Casos de uso", "Prioridad Alta", "Prioridad Media", "Prioridad Baja", "Sin evidencia ALG",
     "Negativos / control", "En Script v0", "Validados", "A modificar"]
r0 = 4
N = len(rows) + 1
for j, h in enumerate(H, 1):
    c = ws_r.cell(row=r0, column=j, value=h)
    c.font, c.fill, c.alignment, c.border = H_FONT, H_FILL, Alignment(wrap_text=True, vertical="center"), BRD
CAT = "'Catálogo CU'!"
for i, ng in enumerate(negocios, r0 + 1):
    n_proc = sum(1 for p in procesos if p["negocio"] == ng)
    vals = [ng, n_proc,
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i})',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$N$2:$N${N},"Alta")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$N$2:$N${N},"Media")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$N$2:$N${N},"Baja")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$N$2:$N${N},"Sin evidencia ALG")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$M$2:$M${N},"Negativo / control")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$R$2:$R${N},"Sí")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$S$2:$S${N},"Validado")',
            f'=COUNTIFS({CAT}$B$2:$B${N},$A{i},{CAT}$S$2:$S${N},"Modificar")']
    for j, v in enumerate(vals, 1):
        c = ws_r.cell(row=i, column=j, value=v)
        c.font, c.border = B_FONT, BRD
        if (i - r0) % 2 == 0:
            c.fill = ALT
tr = r0 + len(negocios) + 1
ws_r.cell(row=tr, column=1, value="Total").font = Font(name=F, bold=True, size=9)
for j in range(2, len(H) + 1):
    L = get_column_letter(j)
    c = ws_r.cell(row=tr, column=j, value=f"=SUM({L}{r0 + 1}:{L}{tr - 1})")
    c.font, c.border = Font(name=F, bold=True, size=9), BRD
ws_r.column_dimensions["A"].width = 30
for j in range(2, len(H) + 1):
    ws_r.column_dimensions[get_column_letter(j)].width = 13
ws_r.row_dimensions[r0].height = 32

# Procesos N1
ws_p = wb.create_sheet("Procesos N1", 2)
hdr_p = ["Orden", "Negocio", "Líder", "Nivel 0", "id N1", "Nivel 1", "Días", "Acciones / funcionalidades", "# CU", "# CU en v0",
         "Vol. ALG 2024", "Vol. ALG 2025", "Prioridad", "Usuarios ALG reales (2024-26)", "Evidencia ALG", "Tablas ALG", "Observaciones"]
rows_p = [[p["orden"], p["negocio"], p["lider"], p["n0"], p["id"], p["n1"], p["dias"], p["acciones"], p["n_cu"], p["n_v0"], p["v24"], p["v25"],
           p["prio"], p["usuarios"], p["tx"], p["tabs"], p["obs"]] for p in procesos]
tabla(ws_p, hdr_p, rows_p, [6, 16, 24, 24, 7, 32, 6, 42, 7, 8, 11, 11, 11, 45, 45, 40, 40])
for i in range(2, len(rows_p) + 2):
    for col in (11, 12):
        ws_p.cell(row=i, column=col).number_format = "#,##0"
for val, col in [("Alta", ROJO), ("Media", AMARILLO), ("Baja", TEAL), ("Sin evidencia ALG", GRIS_CL)]:
    ws_p.conditional_formatting.add(f"M2:M{len(rows_p) + 1}", CellIsRule(operator="equal", formula=[f'"{val}"'], fill=PatternFill("solid", fgColor=col)))

ws_t = wb.create_sheet("Transacciones ALG")
hdr_t = ["Clase ALG", "Acción", "C/V", "Comprobante", "Descripción comprobante"] + [f"Uso {a}" + (" (parcial)" if a in (ANIOS[0], ANIOS[-1]) else "") for a in ANIOS] + \
        ["Total", "Primer uso", "Último uso", "# usuarios 2024-26", "Usuarios principales 2024-26", "Procesos N1", "Ejemplo de registro"]
tabla(ws_t, hdr_t, transacciones, [26, 18, 5, 10, 30] + [10] * len(ANIOS) + [11, 11, 11, 9, 50, 14, 60])
for i in range(2, len(transacciones) + 2):
    for col in range(6, 7 + len(ANIOS)):
        ws_t.cell(row=i, column=col).number_format = "#,##0"

ws_c = wb.create_sheet("Comprobantes ALG")
tabla(ws_c, ["Familia", "C/V", "Código", "Descripción", "Atributos ALG", "Uso desde 07/2024 (registros)", "Procesos N1", "Observación"],
      comprobantes, [34, 5, 10, 45, 60, 14, 22, 36])
for i in range(2, len(comprobantes) + 2):
    ws_c.cell(row=i, column=6).number_format = "#,##0"

ws_v = wb.create_sheet("Variables")
tabla(ws_v, ["Dimensión", "Código", "Valor", "Tabla ALG", "Uso desde 07/2024", "Notas"], variables, [30, 12, 50, 24, 14, 30])
for i in range(2, len(variables) + 2):
    ws_v.cell(row=i, column=5).number_format = "#,##0"

ws_tb = wb.create_sheet("Tablas ALG")
tabla(ws_tb, ["Tabla", "Módulo", "Tamaño exportado (MB)", "# columnas", "Columnas", "Procesos N1 que la usan"], tablas, [32, 20, 12, 9, 90, 24])

ws_h = wb.create_sheet("Hallazgos")
tabla(ws_h, ["Tema", "Hallazgo", "Recomendación"], hallazgos, [28, 100, 60])

out1 = os.path.join(ROOT, "ALG CORE - Base de Casos de Uso v1.xlsx")
wb.calculation.fullCalcOnLoad = True
wb.save(out1)
print("ok ->", out1)

# =================================================================== WORKBOOK 2: SCRIPT v0
wb2 = openpyxl.Workbook()
ws = wb2.active
ws.title = "Instrucciones"
ws.sheet_view.showGridLines = False
ws["A1"] = "ALG CORE - Script de Prueba v0 (nuevo ERP)"
ws["A1"].font = T_FONT
ws["A2"] = f"Generado el {HOY} a partir de 'ALG CORE - Base de Casos de Uso v1.xlsx'"
ws["A2"].font = Font(name=F, size=10, color=GRIS)
ins = [
 ("Alcance v0", "Primera ronda de pruebas. Por acción: hasta 10 escenarios combinatorios si la prioridad es Alta, hasta 5 si es Media y 1 caso base si es Baja o sin evidencia; los escenarios puntuales de las acciones Alta y Media y los negativos de las acciones Alta. Además, 13 ciclos integrados de punta a punta (E2E). El resto de la base queda para la v1."),
 ("Orden sugerido", "1) Cargar los Datos de Prueba (hoja Datos de Prueba). 2) Ejecutar las Pruebas Verticales por proceso. 3) Ejecutar los ciclos E2E. 4) Revisar el Avance."),
 ("Qué completar", "Solo las celdas amarillas: Resultado obtenido, Estado, Nº comprobante / evidencia, Tester, Fecha y Observaciones / Nº incidente."),
 ("Estados", "Pendiente (no ejecutado) · OK (cumple lo esperado) · Error (no cumple: registrar incidente) · Bloqueado (no se puede ejecutar por un error previo o falta de datos) · N/A (no aplica al nuevo ERP)."),
 ("Evidencia", "Registrar el número de comprobante generado y, si hay error, una captura con el mismo ID de la prueba en la carpeta de evidencias."),
 ("Ejemplo de fila completada", "Resultado obtenido: 'Se emitió la OC 0001-00000123 pendiente de autorización N1' · Estado: OK · Evidencia: OC 0001-00000123 · Tester: J. Pérez · Fecha: 15/01/2027"),
]
for i, (k, v) in enumerate(ins, 4):
    ws.cell(row=i, column=1, value=k).font = S_FONT
    c = ws.cell(row=i, column=2, value=v)
    c.font, c.alignment = Font(name=F, size=10), WRAP
    ws.row_dimensions[i].height = max(30, 15 * (len(v) // 110 + 1))
ws.column_dimensions["A"].width = 24
ws.column_dimensions["B"].width = 130

ws_dp = wb2.create_sheet("Datos de Prueba")
tabla(ws_dp, ["ID", "Dato", "Descripción / características que debe tener", "Tablas ALG de referencia", "Código en nuevo ERP", "Cargado (Sí/No)"],
      [list(d) + ["", ""] for d in K.DATOS_PRUEBA], [8, 24, 80, 36, 18, 12], input_cols=(5, 6))

EXEC = ["Resultado obtenido", "Estado", "Nº comprobante / evidencia", "Tester", "Fecha ejecución", "Observaciones / Nº incidente"]
ws_e = wb2.create_sheet("E2E (Horizontal)")
rows_e = []
for cid, nom, neg, pasos in K.E2E:
    for k, (n1, rol, accion, datos, esperado, control) in enumerate(pasos, 1):
        c = cal_by_id.get(n1, {})
        rows_e.append([f"{cid}-{k:02d}", cid, nom, neg, k, n1, c.get("n1", ""), rol, accion, datos, esperado, control, ""] + ["Pendiente"] + [""] * 4)
hdr_e = ["ID Paso", "Ciclo", "Nombre del ciclo", "Negocio", "Paso", "id N1", "Nivel 1", "Rol", "Acción a ejecutar", "Datos de prueba",
         "Resultado esperado", "Punto de control"] + EXEC
tabla(ws_e, hdr_e, rows_e, [11, 8, 30, 14, 5, 6, 26, 18, 50, 14, 45, 16, 35, 11, 18, 14, 12, 30], input_cols=tuple(range(13, 19)))

ws_pv = wb2.create_sheet("Pruebas Verticales")
rows_v = []
k = 0
for x in sorted(catalogo, key=lambda x: 2 if "-SQL-" in x["cu"] else "-UC-" in x["cu"]):  # agregados al final: no corre la numeración PV
    if not x["v0"]:
        continue
    k += 1
    if "-SQL-" in x["cu"]:
        pasos = ("1) Ingresar con un usuario del rol del proceso.\n2) Resolver en ALG CORE lo que hoy hace la sentencia SQL "
                 f"({x['escenario']}), sin SQL directo.\n3) Comparar el resultado con lo que devuelve o cambia la sentencia en ALG.\n"
                 "4) Verificar el permiso (solo los usuarios habilitados) y el registro en la auditoría.\n5) Registrar la evidencia.")
    elif x["clase"] == "Negativo / control":
        pasos = (f"1) Ingresar con un usuario del rol del proceso.\n2) Provocar la condición: {x['detalle']}\n"
                 "3) Verificar la respuesta del sistema.\n4) Verificar que no queden registros parciales (stock, cuenta corriente, contabilidad).")
    else:
        pasos = (f"1) Ingresar con un usuario del rol del proceso.\n2) Ejecutar '{x['accion']}' con los datos del detalle.\n"
                 "3) Confirmar o grabar.\n4) Verificar el resultado esperado y sus efectos (stock, cuenta corriente, impuestos, AFIP/ARCA, asiento según corresponda).\n"
                 "5) Registrar el Nº de comprobante como evidencia.")
    rows_v.append([f"PV-{k:04d}", x["cu"], x["negocio"], x["id"], x["n1"], x["accion"], x["clase"], x["escenario"], x["detalle"],
                   f"Datos de prueba: {DP_X_NEG.get(x['negocio'], '-')}. Usuario con rol habilitado.", pasos, x["resultado"], x["resp"], x["prio"], ""] +
                  ["Pendiente"] + [""] * 4)
hdr_v = ["ID Prueba", "ID CU", "Negocio", "id N1", "Nivel 1", "Acción / Funcionalidad", "Clase de caso", "Escenario", "Detalle del caso",
         "Precondiciones", "Pasos", "Resultado esperado", "Responsable", "Prioridad"] + EXEC
tabla(ws_pv, hdr_v, rows_v, [9, 15, 14, 6, 24, 28, 12, 32, 45, 30, 50, 50, 20, 10, 35, 11, 18, 14, 12, 30], input_cols=tuple(range(15, 21)))

for wsx, col_est, n in [(ws_e, "N", len(rows_e)), (ws_pv, "P", len(rows_v))]:
    dv = DataValidation(type="list", formula1='"Pendiente,OK,Error,Bloqueado,N/A"', allow_blank=False)
    wsx.add_data_validation(dv)
    dv.add(f"{col_est}2:{col_est}{n + 1}")
    for val, color in [("OK", "C6EFCE"), ("Error", "F8CBAD"), ("Bloqueado", "FFE699"), ("N/A", "D9D9D9")]:
        wsx.conditional_formatting.add(f"{col_est}2:{col_est}{n + 1}", CellIsRule(operator="equal", formula=[f'"{val}"'], fill=PatternFill("solid", fgColor=color)))

ws_a = wb2.create_sheet("Avance", 1)
ws_a.sheet_view.showGridLines = False
ws_a["A1"] = "Avance de la ejecución"
ws_a["A1"].font = T_FONT
ws_a["A2"] = "Fórmulas sobre las hojas Pruebas Verticales y E2E (Horizontal); se actualizan a medida que se completa el Estado."
ws_a["A2"].font = Font(name=F, size=9, color=GRIS)
EST = ["Pendiente", "OK", "Error", "Bloqueado", "N/A"]
def bloque(r0, titulo, hoja, col_neg, col_est, n, cats):
    ws_a.cell(row=r0, column=1, value=titulo).font = S_FONT
    hh = ["Negocio", "Total"] + EST + ["% ejecutado", "% OK"]
    for j, h in enumerate(hh, 1):
        c = ws_a.cell(row=r0 + 1, column=j, value=h)
        c.font, c.fill, c.border = H_FONT, H_FILL, BRD
    S_ = f"'{hoja}'!"
    for i, ng in enumerate(cats, r0 + 2):
        vals = [ng, f'=COUNTIFS({S_}${col_neg}$2:${col_neg}${n + 1},$A{i})'] + \
               [f'=COUNTIFS({S_}${col_neg}$2:${col_neg}${n + 1},$A{i},{S_}${col_est}$2:${col_est}${n + 1},"{e}")' for e in EST] + \
               [f'=IF(B{i}=0,0,(B{i}-C{i})/B{i})', f'=IF(B{i}=0,0,D{i}/B{i})']
        for j, v in enumerate(vals, 1):
            c = ws_a.cell(row=i, column=j, value=v)
            c.font, c.border = B_FONT, BRD
            if j >= 8:
                c.number_format = "0.0%"
    t = r0 + 2 + len(cats)
    ws_a.cell(row=t, column=1, value="Total").font = Font(name=F, bold=True, size=9)
    for j in range(2, 8):
        L = get_column_letter(j)
        ws_a.cell(row=t, column=j, value=f"=SUM({L}{r0 + 2}:{L}{t - 1})").font = Font(name=F, bold=True, size=9)
    ws_a.cell(row=t, column=8, value=f"=IF(B{t}=0,0,(B{t}-C{t})/B{t})").number_format = "0.0%"
    ws_a.cell(row=t, column=9, value=f"=IF(B{t}=0,0,D{t}/B{t})").number_format = "0.0%"
    return t + 2
nx = bloque(4, "Pruebas verticales por negocio", "Pruebas Verticales", "C", "P", len(rows_v), list(dict.fromkeys(r[2] for r in rows_v)))
bloque(nx, "Ciclos E2E por negocio", "E2E (Horizontal)", "D", "N", len(rows_e), list(dict.fromkeys(r[3] for r in rows_e)))
ws_a.column_dimensions["A"].width = 30
for j in range(2, 10):
    ws_a.column_dimensions[get_column_letter(j)].width = 12

out2 = os.path.join(ROOT, "ALG CORE - Script de Prueba v0.xlsx")
wb2.calculation.fullCalcOnLoad = True
wb2.save(out2)
print("ok ->", out2, "| pruebas verticales:", len(rows_v), "| pasos E2E:", len(rows_e))
