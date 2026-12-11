"""Sentencias SQL a medida de ALG -> casos de uso.

Uso (desde la raíz del proyecto):
    python scripts/06_sentencias_sql.py <SENTENCIAS_SQL_*.xlsx> [auditoria.duckdb]

Lee:
  - la exportación de sentencias SQL de ALG (SQL_CODIGO, SQL_TITULO, SQL_INC_EXC_USUARIOS, SQL_COMANDO_TEXTO)
  - Tablas_DB/sentencias_sql_usuarios_*.csv (usuarios habilitados por sentencia)
  - la auditoría: registros "clsSentenciaSQLDS (Alta|Modif|Baja) Código: X" de transacciones_auditoria
    (de Tablas_DB/transacciones_auditoria_*.csv, o de una base duckdb ya armada con la tabla audit)
Escribe scripts/sentencias_sql.json, que 02_generar_base_cu.py convierte en casos CU-<N1>-SQL-<código>.
"""
import csv, glob, json, os, re, sys
import duckdb, openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(ROOT, "Tablas_DB")
OUT = os.path.join(ROOT, "scripts", "sentencias_sql.json")
MAX_SQL = 1500  # el texto completo queda en ALG; en el caso va el comienzo

# Proceso Nivel 1 de cada sentencia (por título, tablas y parámetros que toca).
PROCESO = {
    # Liquidación de fletes
    "AJPRE": "3.03", "PREFL": "3.03", "33": "3.03", "34": "3.03", "CFLET": "3.03", "NFLET": "3.03", "VFLET": "3.03",
    "F_PRO": "3.03", "900": "3.03", "131": "3.03",
    # Compra primaria: confirmaciones de venta, campos, distancias, impresión
    "9000": "2.01", "150": "2.01", "999": "2.01", "120": "2.01", "8": "2.01", "9": "2.01",
    # Liquidación, certificados, aplicación de tickets, pago
    "1": "2.15", "2": "2.15", "654": "2.15", "22": "2.15", "23": "2.15", "24": "2.15", "25": "2.15",
    "1112": "2.15", "3434": "2.15", "5555": "2.15", "6666": "2.15", "7777": "2.15",
    "50": "2.14", "51": "2.14", "40": "2.14", "41": "2.14", "42": "2.14", "43": "2.14", "441": "2.14", "448": "2.14",
    "46": "2.14", "47": "2.14", "48": "2.14", "49": "2.14",
    "4": "2.10", "3535": "2.17",
    # Calidad, descargas, entrega, control AFIP
    "44": "2.11", "45": "2.11", "500": "2.11", "501": "2.11", "502": "2.11", "503": "2.11",
    "CDESC": "2.08", "CFERR": "2.08", "DFERR": "2.08", "DESCA": "2.08",
    "LCUPO": "2.07", "601": "2.07", "201": "2.09",
    # Planta y logística
    "CTGTH": "4.01", "VB": "4.01", "VB2": "4.01", "VB3": "4.01", "VB4": "4.01", "VB5": "4.01",
    "130": "4.01", "27": "4.01", "277": "4.01", "603": "4.01", "604": "4.01",
    "600": "3.02", "602": "3.02",
    # Ventas de granos
    "ALG": "5.02", "12": "5.02", "13": "5.02", "200": "5.02", "202": "5.02",
    # Insumos
    "FEC_O": "6.02", "INSF": "9.03", "MCANE": "9.03",
    # Créditos y finanzas
    "18": "19.02", "19": "19.02", "ALERT": "19.02", "P_CO1": "19.02", "P_CO2": "19.02", "3": "19.02",
    "60": "19.02", "8678": "19.02", "8679": "19.02",
    "20": "19.12", "21": "19.12", "700": "19.12", "101": "19.10", "102": "19.10",
    "555": "19.14", "556": "19.14", "1922": "19.13", "1923": "19.13", "6": "19.13",
    "6867": "19.06", "7": "19.03",
    # Impuestos
    "28": "20.04", "29": "20.04", "SISA": "20.01", "26": "20.01",
    # Servicios agropecuarios
    "32": "16.01", "666": "16.08", "504": "16.02", "5523": "16.02",
    # Transversales
    "10": "T.01", "11": "T.01", "100": "T.01", "14": "T.01", "15": "T.01", "16": "T.01", "17": "T.01",
    "SIST1": "T.01", "SIST2": "T.01", "5": "T.02", "789": "T.03", "30": "T.03", "31": "T.03",
}

TIPO = {"SELECT": "Consulta", "WITH": "Consulta", "UPDATE": "Actualización de datos", "DELETE": "Borrado de datos",
        "INSERT": "Alta de datos"}


def fcsv(t):
    c = glob.glob(os.path.join(TAB, t + "_*.csv"))
    return c[0].replace("\\", "/") if c else None


def auditoria(db):
    sql = """select regexp_extract(c, 'C[oó]digo:\\s*(\\S+)', 1) cod, accion, count(*) n, max(ts) ult,
                    string_agg(distinct usuario, ', ' order by usuario) quien
             from src group by 1, 2"""
    if db:
        con = duckdb.connect(db, read_only=True)
        src = "(select ejemplo c, accion, ts, usuario from audit where clase = 'clsSentenciaSQLDS') src"
    else:
        con = duckdb.connect()
        p = fcsv("transacciones_auditoria")
        src = (f"(select trd_comentario c, regexp_extract(trd_comentario, '^cls\\w+\\s*\\(([^)]*)\\)', 1) accion, "
               f"try_cast(trd_fecha_hora as timestamp) ts, trd_usuario usuario "
               f"from read_csv('{p}', header=true, all_varchar=true, quote='\"', escape='\"', ignore_errors=true, "
               f"max_line_size=10000000) where trd_comentario like 'clsSentenciaSQLDS%') src")
    a = {}
    for cod, acc, n, ult, quien in con.execute(sql.replace("from src", "from " + src)).fetchall():
        x = a.setdefault(cod, {"alta": 0, "modif": 0, "baja": 0, "ult": "", "quien": set()})
        x[{"Alta": "alta", "Modif": "modif", "Baja": "baja"}.get(acc, "modif")] += n
        x["ult"] = max(x["ult"], str(ult)[:10])
        x["quien"] |= set(quien.split(", "))
    return a


def main():
    xlsx = sys.argv[1]
    db = sys.argv[2] if len(sys.argv) > 2 else None
    filas = list(openpyxl.load_workbook(xlsx, read_only=True).active.iter_rows(values_only=True))
    h = [str(x) for x in filas[0]]
    usu = {}
    p = fcsv("sentencias_sql_usuarios")
    if p:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for r in csv.DictReader(fh):
                usu.setdefault(r["squ_codigo"], []).append(r["squ_usuario"].strip())
    aud = auditoria(db)
    out, sin_proceso = [], []
    for r in filas[1:]:
        d = dict(zip(h, r))
        cod = str(d["SQL_CODIGO"]).strip()
        txt = (d["SQL_COMANDO_TEXTO"] or "").replace("\r\n", "\n").strip()
        m = re.match(r"\s*(\w+)", txt)
        verbo = m.group(1).upper() if m else ""
        tablas = sorted({t.upper().replace("SYSADMIN.", "") for t in
                         re.findall(r"(?i)\b(?:from|join|update|into|delete)\s+(?!from\b)([A-Za-z_][\w.]*)", txt)} - {"DUAL"})
        parametro = verbo == "UPDATE" and tablas == ["TABLAS"]
        params = [x.strip() for x in re.findall(r"\{[^;{}]+;([^{}]+)\}", txt)]
        a = aud.get(cod)
        if cod not in PROCESO:
            sin_proceso.append(cod)
        out.append({
            "codigo": cod, "titulo": " ".join(str(d["SQL_TITULO"] or "").split()), "n1": PROCESO.get(cod, "T.01"),
            "tipo": "Cambio de parámetro" if parametro else TIPO.get(verbo, "Otra"), "verbo": verbo, "tablas": tablas,
            "parametros": list(dict.fromkeys(params)),
            "usuarios": "Todos salvo los excluidos" if d["SQL_INC_EXC_USUARIOS"] == "E" else len(usu.get(cod, [])),
            "usuarios_lista": sorted(usu.get(cod, []))[:8],
            "aud": {"alta": a["alta"], "modif": a["modif"], "baja": a["baja"], "ult": a["ult"], "quien": sorted(a["quien"])} if a else None,
            "sql": txt if len(txt) <= MAX_SQL else txt[:MAX_SQL] + f"\n… (sigue: {len(txt):,} caracteres en total)".replace(",", "."),
        })
    sin_sentencia = sorted(set(aud) - {o["codigo"] for o in out})
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"fuente": os.path.basename(xlsx), "sin_sentencia_en_alg": sin_sentencia, "sentencias": out}, fh,
                  ensure_ascii=False, indent=1)
    print("sentencias:", len(out), "| con historial en la auditoría:", sum(1 for o in out if o["aud"]),
          "| en la auditoría pero ya no están en ALG:", sin_sentencia)
    if sin_proceso:
        print("AVISO: sin proceso asignado (van a T.01):", sin_proceso)


if __name__ == "__main__":
    main()
