"""
Paso 1 - Resume la tabla transacciones_auditoria de ALG (CSV de ~4 GB) en un archivo chico.

Lee el CSV con DuckDB (sin cargarlo en memoria), separa del comentario de cada registro
la clase de negocio (clsXxxDS), la acción (Alta, Modif, Emitir, ...), el circuito
Compra/Venta y el código de comprobante, y agrega por año.

Uso:
    python 01_resumir_auditoria.py <carpeta Tablas_DB> <salida datos/> [duckdb_tmp]

Salida: datos/auditoria_resumen.csv  (una fila por clase+acción+circuito+comprobante)
"""
import duckdb, glob, os, sys, time

tablas = sys.argv[1]
salida = sys.argv[2]
db = sys.argv[3] if len(sys.argv) > 3 else os.path.join(salida, "_auditoria_tmp.duckdb")

src = glob.glob(os.path.join(tablas, "transacciones_auditoria_*.csv"))[0].replace("\\", "/")
t = time.time()
con = duckdb.connect(db)
existe = con.execute("select count(*) from information_schema.tables where table_name='audit'").fetchone()[0]
if not existe:
    con.execute(f"""
    CREATE TABLE audit AS
    WITH raw AS (
      SELECT trd_sucursal AS suc, TRY_CAST(trd_fecha_hora AS TIMESTAMP) AS ts, trd_usuario AS usuario,
             trim(coalesce(trd_comentario,'')) AS c
      FROM read_csv('{src}', header=true, all_varchar=true, quote='"', escape='"',
                    ignore_errors=true, max_line_size=10000000)
    )
    SELECT suc, ts, year(ts) AS anio, usuario,
      CASE WHEN regexp_matches(c, '^cls\\w+') THEN regexp_extract(c, '^(cls\\w+)', 1)
           ELSE left(regexp_replace(regexp_replace(c, '[0-9]+', '#', 'g'), '\\s+', ' ', 'g'), 60) END AS clase,
      regexp_extract(c, '^cls\\w+\\s*\\(([^)]*)\\)', 1) AS accion,
      regexp_extract(c, 'CompraVenta:\\s*([CV])\\b', 1) AS cv,
      regexp_extract(c, '(?i)(?:Comp|CodComp|TipoConprobante|TipoComprobante|Tipo Comp|TipoComp)\\s*:\\s*([A-Za-z0-9]+)', 1) AS tipocomp,
      left(c, 250) AS ejemplo
    FROM raw
    """)
print("auditoria cargada", con.execute("select count(*) from audit").fetchone()[0], "filas", round(time.time() - t), "s")

# Normaliza los eventos de login fallido / bloqueo (traen el usuario en el texto)
con.execute("""
CREATE OR REPLACE TEMP VIEW a2 AS
SELECT *, CASE
   WHEN clase LIKE 'Clave Erronea de Usuario%' THEN 'Login - Clave errónea'
   WHEN clase LIKE 'Usuario Bloqueado%' THEN 'Login - Usuario bloqueado'
   WHEN clase LIKE 'Usuario no esta habilitado%' THEN 'Login - Usuario no habilitado'
   ELSE clase END AS clase_n
FROM audit
""")
anios = [r[0] for r in con.execute("select distinct anio from a2 where anio is not null order by 1").fetchall()]
cols = ", ".join(f"sum(case when anio={a} then 1 else 0 end) AS n_{a}" for a in anios)
con.execute(f"""
CREATE OR REPLACE TEMP VIEW res AS
WITH u AS (
  SELECT clase_n, accion, cv, tipocomp, usuario, count(*) k
  FROM a2 WHERE anio >= 2024 GROUP BY ALL
), top AS (
  SELECT clase_n, accion, cv, tipocomp,
         string_agg(usuario || ' (' || k || ')', ', ' ORDER BY k DESC) FILTER (WHERE rn <= 8) AS usuarios_top,
         count(*) AS n_usuarios_2024_26
  FROM (SELECT *, row_number() OVER (PARTITION BY clase_n, accion, cv, tipocomp ORDER BY k DESC) rn FROM u)
  GROUP BY ALL
)
SELECT a.clase_n AS clase, a.accion, a.cv, a.tipocomp, {cols}, count(*) AS n_total,
       min(ts)::DATE AS primer_uso, max(ts)::DATE AS ultimo_uso,
       coalesce(t.n_usuarios_2024_26, 0) AS n_usuarios_2024_26,
       t.usuarios_top, any_value(a.ejemplo) AS ejemplo
FROM a2 a LEFT JOIN top t USING (clase_n, accion, cv, tipocomp)
GROUP BY a.clase_n, a.accion, a.cv, a.tipocomp, t.n_usuarios_2024_26, t.usuarios_top
""")
os.makedirs(salida, exist_ok=True)
out = os.path.join(salida, "auditoria_resumen.csv").replace("\\", "/")
con.execute(f"COPY (SELECT * FROM res ORDER BY n_total DESC) TO '{out}' (HEADER, DELIMITER ',')")
print("ok ->", out, con.execute("select count(*) from res").fetchone()[0], "combinaciones")
