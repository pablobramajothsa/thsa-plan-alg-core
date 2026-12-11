"""
Valida que el Catálogo de Casos de Uso contemple los casos que los usuarios clave cargaron en sus planillas
(carpeta "Algoritmo Core - General/Key User - Usuarios Claves", hoja "Casos de Uso" de cada archivo).

Uso:
  python scripts/05_validar_usuarios_clave.py extraer <carpeta_key_users> <carpeta_trabajo>
      Lee las planillas y deja en <carpeta_trabajo>/unidades.json un caso por fila con contenido
      (las filas que solo enumeran variables se suman al caso de arriba) y requerimientos.json.
  python scripts/05_validar_usuarios_clave.py catalogo <carpeta_trabajo> scripts/casos_usuarios_clave.json
      Deja los casos Parcial y No cubierto (sin los "No se usa") listos para que 02_generar_base_cu.py los sume
      al catálogo como CU-<proceso>-UC-001, 002…
  python scripts/05_validar_usuarios_clave.py informe <carpeta_trabajo> <salida.xlsx>
      Junta unidades.json con los resultado_*.json del cruce (un objeto por caso: ku_id, estado,
      cu_ids, falta, comentario) y arma la planilla de validación.

El cruce caso por caso contra el catálogo es un análisis funcional (no una comparación de texto):
se hizo con revisión asistida y cada fila del informe dice qué caso del catálogo lo cubre o qué falta.
"""
import glob, json, os, re, sys
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

VERDE, VERDE_OSC, CREMA, GRIS = "009974", "02543E", "F7F8E5", "636566"
AMARILLO, ROJO, TEAL = "FCBA4D", "E45D46", "44BAB8"
F = "Arial"
HOJAS_FIJAS = {"Key Users", "Calendario1", "CalendarioFINAL", "Ej Catálogo de CU", "Variables OC", "Hoja1", "ctos cpra", "ctos venta"}
s = lambda v: "" if v is None else str(v).strip()


def extraer(carpeta, trabajo):
    filas, reqs = [], []
    for ruta in sorted(glob.glob(os.path.join(carpeta, "*.xlsx"))):
        arch = os.path.basename(ruta)
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        for sh in wb.sheetnames:
            if sh in HOJAS_FIJAS:
                continue
            rows = list(wb[sh].iter_rows(values_only=True))
            h = next((i for i, r in enumerate(rows[:10]) if any(s(v).lower().startswith("id n") for v in r)), None)
            if h is None:  # hojas de requerimientos o mejoras con formato libre
                for i, r in enumerate(rows, 1):
                    t = " | ".join(s(v) for v in r if s(v))
                    if t:
                        reqs.append(dict(archivo=arch, hoja=sh, fila=i, texto=t))
                continue
            idx = {s(v).replace("\n", " "): i for i, v in enumerate(rows[h])}

            def col(r, *nombres):
                for n in nombres:
                    for k, i in idx.items():
                        if k.lower().startswith(n.lower()) and i < len(r):
                            return s(r[i])
                return ""
            ult = {}
            for i, r in enumerate(rows[h + 1:], start=h + 2):
                if col(r, "id N"):
                    ult = dict(idn1=col(r, "id N"), n1=col(r, "Nivel 1"))
                x = dict(archivo=arch, hoja=sh, fila=i, negocio=col(r, "Negocio"), idn1={"2.9": "2.09"}.get(ult.get("idn1", ""), ult.get("idn1", "")),
                         n1=col(r, "Nivel 1") or ult.get("n1", ""), accion=col(r, "Acción"), variables=col(r, "Variables"), escenario=col(r, "Escenario"),
                         detalle=col(r, "Detalle"), resultado=col(r, "Resultado"), responsable=col(r, "Responsable"))
                if any(x[k] for k in ("accion", "variables", "escenario", "detalle", "resultado")):
                    filas.append(x)
    U = []
    for x in filas:
        p = U[-1] if U else None
        solo_var = not (x["escenario"] or x["detalle"] or x["resultado"])
        if p and solo_var and (p["archivo"], p["hoja"], p["idn1"]) == (x["archivo"], x["hoja"], x["idn1"]) and (p["accion"] == x["accion"] or not x["accion"]):
            if x["variables"]:
                p["variables"].append(x["variables"])
            p["filas"].append(x["fila"])
            continue
        mismo = p and (p["archivo"], p["idn1"]) == (x["archivo"], x["idn1"])
        U.append(dict(archivo=x["archivo"], hoja=x["hoja"], filas=[x["fila"]], idn1=x["idn1"], n1=x["n1"], accion=x["accion"] or (p["accion"] if mismo else ""),
                      variables=[x["variables"]] if x["variables"] else [], escenario=x["escenario"], detalle=x["detalle"], resultado=x["resultado"]))
    for i, u in enumerate(U, 1):
        u["ku_id"] = f"KU-{i:03d}"
    os.makedirs(trabajo, exist_ok=True)
    json.dump(U, open(os.path.join(trabajo, "unidades.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(reqs, open(os.path.join(trabajo, "requerimientos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    archivos = sorted(os.path.basename(r) for r in glob.glob(os.path.join(carpeta, "*.xlsx")))
    json.dump(archivos, open(os.path.join(trabajo, "archivos.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{len(filas)} filas con contenido -> {len(U)} casos; {len(reqs)} filas de requerimientos/mejoras; {len(archivos)} archivos")


def no_se_usa(u):
    return "no se usa" in " ".join([u["accion"], u["escenario"], u["detalle"], u["resultado"]] + u["variables"]).lower()


def resultados(trabajo):
    R = {}
    for f in sorted(glob.glob(os.path.join(trabajo, "resultado_*.json"))):
        for x in json.load(open(f, encoding="utf-8")):
            R[x["ku_id"]] = x
    return R


# Procesos de las planillas que no existen en el catálogo actual, sin caso cercano: a dónde van.
DESTINO = {"KU-190": "5.01", "KU-213": "2.04"}


def catalogo(trabajo, salida):
    U = json.load(open(os.path.join(trabajo, "unidades.json"), encoding="utf-8"))
    R = resultados(trabajo)
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cu = json.load(open(os.path.join(raiz, "app", "data", "cu.json"), encoding="utf-8"))
    procesos = {r[cu["campos"].index("idn1")] for r in cu["filas"]}
    out = []
    for u in U:
        x = R[u["ku_id"]]
        if x["estado"] == "Cubierto" or no_se_usa(u):
            continue
        ref = [c for c in (x.get("cu_ids") or []) if c.startswith("CU-") and "-UC-" not in c]
        idn1 = u["idn1"] if u["idn1"] in procesos else DESTINO.get(u["ku_id"]) or (ref[0].split("-")[1] if ref else "")
        if idn1 not in procesos:
            sys.exit(f"{u['ku_id']}: no sé a qué proceso va ({u['idn1']!r})")
        quien = os.path.splitext(u["archivo"])[0]
        fl = u["filas"]
        original = " · ".join(t for t in (u["escenario"], u["detalle"]) if t)
        esc = re.sub(r"^(agregar( un| el)?( escenario| caso)?|falta)\s*:\s*", "", x["falta"].strip(), flags=re.I)
        esc = esc[:1].upper() + esc[1:]
        res = u["resultado"]
        if not res:
            m = re.search(r"\bverific(?:ar|a|ando) que (.+)$", esc, re.I)
            res = f"Se verifica que {m.group(1).rstrip('.')}." if m else \
                "Se cumple lo descripto en el escenario; lo confirma el usuario clave que lo pidió."
        acc = u["accion"] or u["n1"]
        if acc.isupper():
            acc = acc.capitalize()
        out.append(dict(ku=u["ku_id"], idn1=idn1, accion=acc, variables="; ".join(u["variables"]),
                        escenario=esc, resultado=res,
                        detalle=(f"Pedido por {quien} (planilla de usuario clave, hoja {u['hoja']}, fila {fl[0] if len(fl) == 1 else f'{fl[0]}-{fl[-1]}'}). "
                                 + (f"Texto original: {original}. " if original else "")
                                 + (f"Amplía {', '.join(ref)}." if x["estado"] == "Parcial" and ref else "Caso nuevo: no había equivalente en el catálogo.")),
                        estado=x["estado"], ref=ref))
    json.dump(out, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(out), "casos ->", salida)


def encabezado(ws, r, hdr, widths):
    for j, (h, w) in enumerate(zip(hdr, widths), 1):
        c = ws.cell(row=r, column=j, value=h)
        c.font = Font(name=F, bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor=VERDE)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = w


def cuerpo(ws, r0, rows, wrap_cols=()):
    borde = Border(bottom=Side(style="thin", color="E2E4DE"))
    for i, row in enumerate(rows):
        for j, v in enumerate(row, 1):
            c = ws.cell(row=r0 + i, column=j, value=v)
            c.font = Font(name=F, size=9)
            c.alignment = Alignment(wrap_text=j in wrap_cols, vertical="top")
            c.border = borde
            if i % 2:
                c.fill = PatternFill("solid", fgColor=CREMA)


def informe(trabajo, salida):
    U = json.load(open(os.path.join(trabajo, "unidades.json"), encoding="utf-8"))
    R = resultados(trabajo)
    # Lo que el usuario clave marcó como "No se usa" no es un faltante del catálogo: se separa para confirmar el descarte.
    for u in U:
        if no_se_usa(u) and u["ku_id"] in R and R[u["ku_id"]]["estado"] != "Cubierto":
            R[u["ku_id"]] = {**R[u["ku_id"]], "estado": "No se usa", "falta": "El usuario clave indica que no se usa: confirmar si se descarta."}
    faltan = [u["ku_id"] for u in U if u["ku_id"] not in R]
    if faltan:
        sys.exit(f"Faltan resultados para {len(faltan)} casos: {faltan[:10]}")
    reqs = json.load(open(os.path.join(trabajo, "requerimientos.json"), encoding="utf-8"))
    archivos = json.load(open(os.path.join(trabajo, "archivos.json"), encoding="utf-8"))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Resumen"
    ws.sheet_view.showGridLines = False
    ws["A1"] = "Validación: casos de los usuarios clave contra el Catálogo de Casos de Uso"
    ws["A1"].font = Font(name=F, size=14, bold=True, color=VERDE_OSC)
    ws["A2"] = ("Fuente: hoja 'Casos de Uso' de cada planilla en Algoritmo Core - General / Key User - Usuarios Claves. "
                "Cada caso = una fila con contenido; las filas que solo enumeran variables se suman al caso de arriba.")
    ws["A2"].font = Font(name=F, size=9, color=GRIS)
    ws["A3"] = ("Cubierto: el catálogo ya lo prueba. Parcial: el catálogo prueba la operación pero le falta la variante o el control que pide "
                "el usuario (columna 'Qué falta en el catálogo'). No cubierto: no hay caso equivalente. No se usa: el usuario lo anotó como función de ALG que no usa.")
    ws["A3"].font = Font(name=F, size=9, color=GRIS)
    hdr = ["Planilla del usuario clave", "Casos cargados", "Cubierto", "Parcial", "No cubierto", "No se usa", "% cubierto", "Filas de requerimientos / mejoras"]
    encabezado(ws, 5, hdr, [52, 14, 12, 12, 14, 12, 12, 18])
    n_det = len(U) + 1
    for i, a in enumerate(archivos):
        r = 6 + i
        ws.cell(row=r, column=1, value=a)
        ws.cell(row=r, column=2, value=f'=COUNTIF(Detalle!$B$2:$B${n_det},A{r})')
        for j, est in ((3, "Cubierto"), (4, "Parcial"), (5, "No cubierto"), (6, "No se usa")):
            ws.cell(row=r, column=j, value=f'=COUNTIFS(Detalle!$B$2:$B${n_det},$A{r},Detalle!$L$2:$L${n_det},"{est}")')
        ws.cell(row=r, column=7, value=f'=IF(B{r}-F{r}=0,"-",C{r}/(B{r}-F{r}))').number_format = "0%"
        ws.cell(row=r, column=8, value=sum(1 for q in reqs if q["archivo"] == a))
        for j in range(1, 9):
            ws.cell(row=r, column=j).font = Font(name=F, size=10)
    rt = 6 + len(archivos)
    ws.cell(row=rt, column=1, value="Total").font = Font(name=F, bold=True)
    for j in (2, 3, 4, 5, 6, 8):
        L = get_column_letter(j)
        ws.cell(row=rt, column=j, value=f"=SUM({L}6:{L}{rt - 1})").font = Font(name=F, bold=True)
    c = ws.cell(row=rt, column=7, value=f'=IF(B{rt}-F{rt}=0,"-",C{rt}/(B{rt}-F{rt}))')
    c.number_format = "0%"
    c.font = Font(name=F, bold=True)
    ws.cell(row=rt + 3, column=1, value="% cubierto = Cubierto / (casos cargados - No se usa).").font = Font(name=F, size=9, color=GRIS)
    ws.cell(row=rt + 2, column=1, value="Los archivos con 0 casos tienen la hoja 'Casos de Uso' solo con los procesos, sin acciones ni escenarios cargados.").font = Font(name=F, size=9, color=GRIS)
    ws.freeze_panes = "A6"

    wd = wb.create_sheet("Detalle")
    H = ["ID", "Planilla", "Hoja", "Filas", "Proceso N1", "Nombre N1 (planilla)", "Acción / funcionalidad", "Variables", "Escenario", "Detalle", "Resultado esperado",
         "Estado", "Casos del catálogo", "Qué falta en el catálogo", "Comentario"]
    encabezado(wd, 1, H, [9, 30, 13, 9, 9, 26, 30, 30, 38, 38, 30, 13, 26, 48, 44])
    rows = []
    for u in U:
        x = R[u["ku_id"]]
        fl = u["filas"]
        rows.append([u["ku_id"], u["archivo"], u["hoja"], f"{fl[0]}" if len(fl) == 1 else f"{fl[0]}-{fl[-1]}", u["idn1"], u["n1"], u["accion"], "; ".join(u["variables"]),
                     u["escenario"], u["detalle"], u["resultado"], x["estado"], ", ".join(x.get("cu_ids") or []), x.get("falta", ""), x.get("comentario", "")])
    cuerpo(wd, 2, rows, wrap_cols=(6, 7, 8, 9, 10, 11, 13, 14, 15))
    rng = f"L2:L{n_det}"
    for val, col in (("Cubierto", VERDE), ("Parcial", AMARILLO), ("No cubierto", ROJO), ("No se usa", "E2E4DE")):
        wd.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{val}"'], fill=PatternFill("solid", fgColor=col)))
    wd.freeze_panes = "B2"
    wd.auto_filter.ref = f"A1:{get_column_letter(len(H))}{n_det}"

    wp = wb.create_sheet("Para agregar")
    Hp = ["ID", "Planilla", "Proceso N1", "Acción / funcionalidad", "Estado", "Casos del catálogo más cercanos", "Qué falta en el catálogo"]
    encabezado(wp, 1, Hp, [9, 30, 9, 34, 13, 30, 70])
    rp = [[u["ku_id"], u["archivo"], u["idn1"], u["accion"], R[u["ku_id"]]["estado"], ", ".join(R[u["ku_id"]].get("cu_ids") or []), R[u["ku_id"]].get("falta", "")]
          for u in U if R[u["ku_id"]]["estado"] != "Cubierto"]
    cuerpo(wp, 2, rp, wrap_cols=(4, 6, 7))
    wp.freeze_panes = "B2"
    wp.auto_filter.ref = f"A1:G{len(rp) + 1}"

    wr = wb.create_sheet("Requerimientos y mejoras")
    encabezado(wr, 1, ["Planilla", "Hoja", "Fila", "Texto"], [34, 24, 7, 120])
    cuerpo(wr, 2, [[q["archivo"], q["hoja"], q["fila"], q["texto"]] for q in reqs], wrap_cols=(4,))
    wr.freeze_panes = "A2"
    wr.auto_filter.ref = f"A1:D{len(reqs) + 1}"
    wb.save(salida)
    tot = {e: sum(1 for x in R.values() if x["estado"] == e) for e in ("Cubierto", "Parcial", "No cubierto", "No se usa")}
    print("ok ->", salida, tot)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "extraer":
        extraer(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "catalogo":
        catalogo(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "informe":
        informe(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
