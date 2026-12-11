"""
Paso 3 - Genera "ALG CORE - Plan de Implementación y Pruebas v0.xlsx".

Toma la Base de Casos de Uso v1 y el Script de Prueba v0 (pasos 1 y 2) y arma:
plan de trabajo (Gantt), plan de implementación (estrategia, migración, cutover),
plan de pruebas IT (integrales del sistema) y plan de pruebas UAT (aceptación de usuarios),
con planillas de seguimiento, defectos, RACI y riesgos.

Las métricas de volumen (VOL) salen de transacciones_auditoria 2025 (clases de negocio cls*,
sin login ni consultas de la API de SiloHub). Si cambian los datos, actualizarlas.

Uso:
    python 03_generar_planes.py <carpeta del proyecto>
"""
import datetime, os, sys
from collections import Counter, defaultdict
import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "ALG CORE - Base de Casos de Uso v1.xlsx")
SCRIPT = os.path.join(ROOT, "ALG CORE - Script de Prueba v0.xlsx")
OUT = os.path.join(ROOT, "ALG CORE - Plan de Implementación y Pruebas v0.xlsx")

# ----------------------------------------------------------------- estilos (identidad TH)
VERDE, VERDE_OSC, CREMA, GRIS, GRIS_CL = "009974", "02543E", "F7F8E5", "636566", "939598"
AMARILLO, ROJO, TEAL = "FCBA4D", "E45D46", "44BAB8"
F = "Arial"
H_FONT = Font(name=F, bold=True, color="FFFFFF", size=10)
H_FILL = PatternFill("solid", fgColor=VERDE)
B_FONT = Font(name=F, size=9)
BB_FONT = Font(name=F, size=9, bold=True, color=VERDE_OSC)
T_FONT = Font(name=F, bold=True, size=14, color=VERDE_OSC)
S_FONT = Font(name=F, bold=True, size=11, color=VERDE_OSC)
N_FONT = Font(name=F, size=9, italic=True, color=GRIS)
ALT = PatternFill("solid", fgColor=CREMA)
INP = PatternFill("solid", fgColor="FFF6D9")
FASE_FILL = PatternFill("solid", fgColor="D9EFE8")
THIN = Side(style="thin", color=GRIS_CL)
BRD = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CEN = Alignment(horizontal="center", vertical="top", wrap_text=True)
DMY = "dd/mm/yyyy"


def tabla(ws, headers, rows, widths=None, r0=1, zebra=True, input_cols=(), freeze=True, filtro=True):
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
    if freeze:
        ws.freeze_panes = ws.cell(row=r0 + 1, column=1)
    if filtro and rows:
        ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(headers))}{r0 + len(rows)}"
    ws.row_dimensions[r0].height = 32
    return r0 + len(rows)


def titulo(ws, texto, sub=None):
    ws["A1"] = texto
    ws["A1"].font = T_FONT
    if sub:
        ws["A2"] = sub
        ws["A2"].font = N_FONT
    ws.sheet_view.showGridLines = False


def seccion(ws, r, texto):
    ws.cell(row=r, column=1, value=texto).font = S_FONT
    return r + 1


def lista(ws, r0, col, opciones, n):
    dv = DataValidation(type="list", formula1='"' + ",".join(opciones) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{col}{r0}:{col}{r0 + n - 1}")


def semaforo(ws, rango, verdes=(), amarillos=(), rojos=()):
    for vals, color in ((verdes, "C6EFCE"), (amarillos, "FFEB9C"), (rojos, "F8CBAD")):
        for v in vals:
            ws.conditional_formatting.add(rango, CellIsRule(operator="equal", formula=[f'"{v}"'], fill=PatternFill("solid", fgColor=color)))


# ----------------------------------------------------------------- datos de entrada
wb_b = openpyxl.load_workbook(BASE, read_only=True)
cat = list(wb_b["Catálogo CU"].iter_rows(values_only=True))
HC = {h: i for i, h in enumerate(cat[0])}
CU = [dict(zip(cat[0], r)) for r in cat[1:] if r[0]]
TAB_MB = {r[0]: r[2] for r in wb_b["Tablas ALG"].iter_rows(min_row=2, values_only=True) if r[0]}
PROC = [dict(zip(next(wb_b["Procesos N1"].iter_rows(max_row=1, values_only=True)), r))
        for r in wb_b["Procesos N1"].iter_rows(min_row=2, values_only=True) if r[0] is not None]
wb_s = openpyxl.load_workbook(SCRIPT, read_only=True)
pv = list(wb_s["Pruebas Verticales"].iter_rows(values_only=True))
PV_X_CU = {r[1]: r[0] for r in pv[1:] if r[0]}
e2e = list(wb_s["E2E (Horizontal)"].iter_rows(values_only=True))
E2E = [dict(zip(e2e[0], r)) for r in e2e[1:] if r[0]]
CICLOS_E2E = {}
for p in E2E:
    CICLOS_E2E.setdefault(p["Ciclo"], (p["Nombre del ciclo"], p["Negocio"]))

NEGOCIOS = ["Granos", "Insumos", "Granos e Insumos (Logística)", "Combustible", "SS.AA.", "Compras Generales",
            "Créditos y Finanzas", "Contabilidad", "Impuestos", "RR.HH.", "Transversal"]
NEG_E2E = {"Granos": "Granos", "Insumos": "Insumos", "Granos / Insumos": "Granos", "Combustible": "Combustible",
           "Logística": "Granos e Insumos (Logística)", "Compras Generales": "Compras Generales",
           "Créditos y Finanzas": "Créditos y Finanzas", "SS.AA.": "SS.AA.", "Contabilidad / Impuestos": "Contabilidad"}
RESP_NEG = defaultdict(Counter)
for c in CU:
    if c["Responsable del Caso"] and c["Responsable del Caso"] != "(a definir)":
        RESP_NEG[c["Negocio"]][c["Responsable del Caso"]] += 1

# Volúmenes ALG 2025 (transacciones_auditoria, clases de negocio cls*; ver docstring)
VOL = dict(
    meses=[196549, 166546, 184621, 230213, 226600, 201115, 193601, 192654, 192077, 164833, 150522, 220325],
    usuarios_mes=[178, 177, 181, 183, 189, 191, 186, 180, 188, 179, 182, 184],
    prom_dia_habil=8593, p95_dia=19109, pico_dia=84817, pico_dia_fecha="30/09/2025",
    pico_hora=27512, pico_hora_fecha="30/07/2025 15 h", usuarios_hora=98, usuarios_anio=216, sucursales=19,
    fin_de_mes_pct=0.47, silohub_anio=1_970_000)
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

wb = openpyxl.Workbook()
wb.calculation.fullCalcOnLoad = True
PT = "'Plan de Trabajo'!"
PAR = "Parámetros!"

# =================================================================== Léeme
ws = wb.active
ws.title = "Léeme"
titulo(ws, "ALG CORE - Plan de Implementación y Pruebas v0",
       f"Generado el {datetime.date.today():%d/%m/%Y} a partir de la Base de Casos de Uso v1 y del Script de Prueba v0.")
filas = [
    ("Parámetros", "Fecha de inicio, fecha objetivo de salida y productividad de ejecución. Todo el plan se recalcula desde acá."),
    ("Plan de Trabajo", "Plan de trabajo de la implementación por fases, con predecesoras, duraciones en semanas y diagrama de Gantt."),
    ("Implementación", "Estrategia de salida, ventana recomendada según el volumen real de ALG, criterios Go / No-Go y contingencia."),
    ("Migración", "Objetos a migrar (maestros, saldos y pendientes), tablas de ALG de origen, criterio y validación de cada uno."),
    ("Cutover", "Lista de actividades de la puesta en marcha (D-30 a D+60) con fecha calculada desde la fecha de salida."),
    ("Estrategia de Pruebas", "Qué es IT y qué es UAT, quién ejecuta, entornos, criterios de entrada y salida y severidad de defectos."),
    ("Plan IT", "Ciclos IT1, IT2 e IT3: alcance, fechas, casos por negocio, interfaces y pruebas de volumen y rendimiento."),
    ("Casos IT", f"Los {len(CU):,} casos de uso".replace(",", ".") + " y los 13 ciclos E2E asignados a un ciclo IT, con columnas para registrar la ejecución."),
    ("Plan UAT", "Ciclos UAT1 y UAT2, sesiones por negocio con sus usuarios clave, escenarios de día típico y cierre de mes."),
    ("Casos UAT", "Escenarios que ejecutan los usuarios clave (E2E, casos de prioridad Alta y Media, día típico), con su registro."),
    ("Aceptación UAT", "Tablero de aceptación por negocio, con el cálculo del criterio de salida y la firma del usuario clave."),
    ("Defectos", "Registro único de defectos de IT y UAT, con severidad, estado y responsable."),
    ("RACI", "Quién es responsable, aprueba, es consultado o informado en cada actividad."),
    ("Riesgos", "Riesgos del proyecto, varios surgidos de los hallazgos de la Base de Casos de Uso, con su mitigación."),
]
r = tabla(ws, ["Hoja", "Contenido"], filas, [24, 110], r0=4, freeze=False, filtro=False)
r = seccion(ws, r + 2, "Convenciones")
ws.cell(row=r, column=1, value="Celda a completar").fill = INP
ws.cell(row=r, column=2, value="Las celdas amarillo claro son de carga (fechas, duraciones, estados, ejecutores). El resto son fórmulas o datos de referencia.")
ws.cell(row=r + 1, column=1, value="IT")
ws.cell(row=r + 1, column=2, value="Pruebas Integrales del sistema: las ejecuta el equipo de proyecto (TH Tecnología + proveedor) antes de entregar el sistema a los usuarios.")
ws.cell(row=r + 2, column=1, value="UAT")
ws.cell(row=r + 2, column=2, value="Pruebas de Aceptación de Usuarios: las ejecutan los usuarios clave de cada negocio y terminan con la firma de aceptación.")
ws.cell(row=r + 3, column=1, value="Fórmulas")
ws.cell(row=r + 3, column=2, value="Las fechas, conteos y porcentajes se calculan al abrir el archivo en Excel.")
for rr in range(r, r + 4):
    for cc in (1, 2):
        ws.cell(row=rr, column=cc).font = B_FONT
    ws.cell(row=rr, column=2).alignment = WRAP
r = seccion(ws, r + 5, "Supuestos a confirmar")
sup = ["El nuevo ERP reemplaza el núcleo de ALG para todos los negocios en una única salida (big bang); ver hoja Implementación.",
       "Inicio del proyecto el 04/01/2027 y salida en vivo el 01/10/2027, con maestros y partidas abiertas migrados al 30/09/2027. Se cambian en Parámetros.",
       "El proveedor es Algoritmo (ALG CORE). Las duraciones son referencias: se ajustan con el plan de trabajo de Algoritmo.",
       "Desde el 04/01/2027 hay un ambiente de pruebas propio con el circuito de Insumos configurado; los maestros se importan tal cual de ALG para tener volumen. La depuración final se hace sobre ALG productivo antes de la migración del 30/09.",
       "Agentes de IA y usuarios prueban en ventanas o empresas separadas, con usuarios de agente de nomenclatura propia, para no pisarse los datos.",
       "El cierre de ejercicio no figura en el export (falta la tabla ejercicios); si conviene salir con el inicio de ejercicio, mover la fecha objetivo.",
       "Se migran maestros, saldos y pendientes. El histórico de comprobantes queda en ALG en modo consulta."]
for i, s_ in enumerate(sup):
    c = ws.cell(row=r + i, column=1, value=f"{i + 1}.")
    c.font = B_FONT
    c = ws.cell(row=r + i, column=2, value=s_)
    c.font, c.alignment = B_FONT, WRAP

# =================================================================== Parámetros
ws = wb.create_sheet("Parámetros")
titulo(ws, "Parámetros del plan", "Cambiar las celdas amarillas: fechas y duraciones de todas las hojas se recalculan.")
par = [
    ("Fecha de inicio del proyecto (lunes)", datetime.date(2027, 1, 4), "Primer día de la fase 0. Debe ser lunes."),
    ("Fecha objetivo de salida en vivo", datetime.date(2027, 10, 1), "Primer día hábil de un mes de bajo volumen (ver hoja Implementación)."),
    ("Salida según el plan de trabajo", f"=INDEX({PT}$J:$J,MATCH(\"H6\",{PT}$A:$A,0))", "Fecha del hito H6 (salida en vivo) del Plan de Trabajo."),
    ("Holgura hasta la fecha objetivo (semanas)", "=ROUND((C5-C6)/7,1)", "Si es negativa, el plan no llega a la fecha objetivo."),
    ("Mes de salida", "=INDEX({\"Ene\",\"Feb\",\"Mar\",\"Abr\",\"May\",\"Jun\",\"Jul\",\"Ago\",\"Sep\",\"Oct\",\"Nov\",\"Dic\"},MONTH(C5))", ""),
    ("Alerta de ventana", "=IF(OR(MONTH(C5)=4,MONTH(C5)=5,MONTH(C5)=6,MONTH(C5)=12),\"Mes de alto volumen: no recomendado\",IF(DAY(C5)>5,\"No es inicio de mes\",\"Ventana adecuada\"))",
     "Abril a junio (cosecha gruesa) y diciembre son los meses de mayor volumen en ALG."),
    ("Casos por día por tester (IT)", 15, "Productividad para estimar días de ejecución en IT."),
    ("Casos por día por usuario clave (UAT)", 10, "Productividad para estimar días de ejecución en UAT."),
    ("Testers disponibles en IT", 4, "Personas del equipo de proyecto dedicadas a ejecutar IT."),
    ("% mínimo de casos OK para salir de IT y UAT", 0.95, "Criterio de salida (además de 0 defectos críticos y altos abiertos)."),
]
tabla(ws, ["Parámetro", "", "Valor", "Nota"], [], [42, 2, 22, 80], r0=3, freeze=False, filtro=False)
for i, (k, v, n) in enumerate(par, 4):
    ws.cell(row=i, column=1, value=k).font = B_FONT
    c = ws.cell(row=i, column=3, value=v)
    c.font, c.border = B_FONT, BRD
    ws.cell(row=i, column=4, value=n).font = N_FONT
    if not (isinstance(v, str) and v.startswith("=")):
        c.fill = INP
    if isinstance(v, datetime.date) or i == 6:
        c.number_format = DMY
ws["C13"].number_format = "0%"
ws.conditional_formatting.add("C9", FormulaRule(formula=['C9<>"Ventana adecuada"'], fill=PatternFill("solid", fgColor="F8CBAD")))
ws.conditional_formatting.add("C7", CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor="F8CBAD")))
P_INICIO, P_SALIDA, P_PROD_IT, P_PROD_UAT, P_TESTERS, P_OK = (f"{PAR}$C$4", f"{PAR}$C$5", f"{PAR}$C$10",
                                                              f"{PAR}$C$11", f"{PAR}$C$12", f"{PAR}$C$13")

# =================================================================== Plan de Trabajo
# (id, tipo, nombre, responsable, entregable, predecesora, desfase_sem, duracion_sem)
TAREAS = [
    ("F0", "Fase", "Fase 0 - Inicio y gobierno del proyecto"),
    ("0.1", "Tarea", "Kickoff y conformación de equipos (sponsor, PM, líderes y usuarios clave por negocio)", "PM TH", "Acta de inicio y organigrama del proyecto", "", 0, 1),
    ("0.2", "Tarea", "Plan de proyecto, comités y circuito de aprobación", "PM TH / PM proveedor", "Plan aprobado; comité semanal y de dirección quincenal", "0.1", 0, 1),
    ("0.3", "Tarea", "Provisión de entornos (desarrollo, IT, UAT, producción) y accesos", "TH Tecnología / Proveedor", "Entornos disponibles", "0.1", 0, 3),
    ("0.4", "Tarea", "Herramienta de gestión de pruebas y defectos", "Líder de pruebas", "Herramienta configurada (o este libro)", "0.1", 0, 1),
    ("0.5", "Tarea", "Ambiente de pruebas TH disponible el 04/01 con el circuito de Insumos configurado y los maestros importados tal cual de ALG", "Algoritmo / TH Tecnología", "Ambiente de pruebas con Insumos y volumen de datos", "", 0, 1),
    ("0.6", "Tarea", "Ventanas o empresas separadas para agentes de IA y para usuarios; usuarios de agente con nomenclatura propia", "TH Tecnología", "Dos ambientes y usuarios de agente identificables en la auditoría", "0.5", 0, 2),
    ("0.7", "Tarea", "Revisión interna del plan y de la Base de Casos de Uso (equipo de proyecto y gerencia) antes de liberarla", "PM TH / Gerencia", "Plan y catálogo con aval interno", "", 0, 1),
    ("H0", "Hito", "Hito H0: proyecto iniciado", "Sponsor", "", "0.2", 0, 0),
    ("F1", "Fase", "Fase 1 - Validación de casos de uso y diseño (fit-gap)"),
    ("1.9", "Tarea", "Inducción a los usuarios clave: qué contempla el catálogo y qué no (EESS de Combustible, Siembras Asociadas, consultas a medida, comisiones)", "PM TH", "Correo de inducción y reunión por negocio", "0.7", 1, 1),
    ("1.1", "Tarea", f"Validar la Base de Casos de Uso con los usuarios clave ({len(CU):,} casos): aprobar, marcar No aplica con motivo, proponer cambios y agregar los que falten".replace(",", "."), "Usuarios clave", "Catálogo aprobado por cada usuario clave (en la app)", "H0", 0, 4),
    ("1.2", "Tarea", "Confirmar los 13 procesos sin evidencia en ALG y depurar los 121 comprobantes sin uso", "Líderes de negocio", "Alcance confirmado y lista de comprobantes a no migrar", "H0", 0, 2),
    ("1.3", "Tarea", "Talleres fit-gap por negocio sobre los procesos N1", "Proveedor / Usuarios clave", "Documento fit-gap por negocio", "H0", 0, 5),
    ("1.4", "Tarea", "Diseño de estructura y parametrización (empresas, 19 sucursales, depósitos, plan de cuentas, comprobantes)", "Proveedor / Contabilidad", "Documento de parametrización", "H0", 2, 4),
    ("1.5", "Tarea", "Diseño de integraciones (ARCA/AFIP, ARBA, SENASA, bancos, SiloHub, entregadores, balanzas)", "TH Tecnología", "Especificación de interfaces", "H0", 2, 4),
    ("1.6", "Tarea", "Estrategia y diseño de migración; pedir las tablas faltantes del export de ALG", "Equipo de datos", "Plan de migración y reglas de depuración", "H0", 1, 4),
    ("1.7", "Tarea", "Diseño de roles, perfiles, segregación de funciones y usuarios de servicio", "Seguridad TH / Auditoría", "Matriz de roles", "1.3", 0, 2),
    ("1.8", "Tarea", "Ajustar el Script de Prueba v0 al fit-gap (pasa a v1)", "Líder de pruebas", "Script de Prueba v1", "1.1", 0, 1),
    ("H1", "Hito", "Hito H1: diseño aprobado (fit-gap firmado)", "Comité de dirección", "", "1.7", 0, 0),
    ("FA", "Fase", "Fase A - Ambiente de pruebas, agentes y punto de control de abril"),
    ("A.1", "Tarea", "Agentes de IA en su ventana: volumen de datos, casuística del catálogo y documentación propia (instructivos de trabajo)", "TH Tecnología", "Datos de volumen, casos corridos y borradores de instructivos", "0.6", 0, 14),
    ("A.2", "Tarea", "Recorrido de los usuarios clave en el ambiente de pruebas: Insumos primero, el resto a medida que se configura", "Usuarios clave", "Usuarios clave que entraron y probaron su circuito", "H0", 0, 15),
    ("A.3", "Tarea", "Enlazar las pruebas con la auditoría de ALG CORE por usuario (agentes y usuarios clave) para el monitoreo de avance", "TH Tecnología", "Tablero de avance por usuario desde la auditoría", "0.6", 2, 3),
    ("HA", "Hito", "Hito HA: punto de control de abril: los usuarios clave confirman si el sistema les sirve", "Comité de dirección", "", "A.2", 0, 0),
    ("F2", "Fase", "Fase 2 - Construcción y configuración"),
    ("2.1", "Tarea", "Parametrización del sistema por negocio", "Proveedor", "Sistema parametrizado en el entorno IT", "H1", 0, 8),
    ("2.2", "Tarea", "Desarrollo de los gaps aprobados", "Proveedor", "Desarrollos con prueba unitaria", "H1", 0, 10),
    ("2.3", "Tarea", "Desarrollo de integraciones e interfaces", "TH Tecnología / Proveedor", "Interfaces en el entorno IT", "H1", 0, 10),
    ("2.4", "Tarea", "Reportes, formularios legales y libros (IVA, 1116, CPE)", "Proveedor / Impuestos", "Reportes y formularios", "H1", 2, 6),
    ("2.5", "Tarea", "Procesos de migración y mock 1 (maestros)", "Equipo de datos", "Mock 1 cargado y conciliado", "H1", 0, 8),
    ("2.6", "Tarea", "Configuración de roles y usuarios de prueba", "Seguridad TH", "Usuarios por rol en IT", "H1", 6, 2),
    ("2.7", "Tarea", "Carga de los datos de prueba (DP-01 a DP-90) en el entorno IT", "Líder de pruebas", "Datos de prueba disponibles", "H1", 8, 2),
    ("2.8", "Tarea", "Entrega de la versión para IT con prueba unitaria del proveedor", "Proveedor", "Versión instalada en IT", "2.2", 0, 1),
    ("H2", "Hito", "Hito H2: versión lista para IT", "PM TH", "", "2.8", 0, 0),
    ("F3", "Fase", "Fase 3 - Pruebas integrales (IT)"),
    ("3.1", "Tarea", "IT1 - Pruebas funcionales por proceso", "Equipo de pruebas", "Casos IT1 ejecutados", "H2", 0, 3),
    ("3.2", "Tarea", "Corrección de defectos (continua durante IT)", "Proveedor", "Defectos resueltos y re-testeados", "H2", 1, 7),
    ("3.3", "Tarea", "IT2 - Pruebas integradas E2E, interfaces, seguridad y controles", "Equipo de pruebas", "13 ciclos E2E e interfaces OK", "3.1", 0, 3),
    ("3.4", "Tarea", "Mock 2 de migración (maestros + saldos) y conciliación", "Equipo de datos", "Saldos conciliados contra ALG", "3.1", 0, 2),
    ("3.5", "Tarea", "IT3 - Regresión, datos migrados, volumen, rendimiento y cierre de mes simulado", "Equipo de pruebas / TH Tecnología", "Informe de cierre de IT", "3.3", 0, 2),
    ("H3", "Hito", "Hito H3: salida de IT (criterios cumplidos)", "Comité de dirección", "", "3.5", 0, 0),
    ("F4", "Fase", "Fase 4 - Pruebas de aceptación de usuarios (UAT)"),
    ("4.1", "Tarea", "Capacitación de usuarios clave en el nuevo sistema", "Proveedor", "Usuarios clave capacitados", "H2", 4, 2),
    ("4.2", "Tarea", "Preparación de UAT: guiones, agenda por negocio, usuarios y datos (mock 2)", "Líder de pruebas", "Agenda UAT y guiones", "H2", 5, 2),
    ("4.3", "Tarea", "UAT1 - Escenarios por negocio y E2E", "Usuarios clave", "Casos UAT1 ejecutados", "H3", 0, 3),
    ("4.4", "Tarea", "Corrección de defectos de UAT", "Proveedor", "Defectos resueltos y re-testeados", "H3", 1, 3),
    ("4.5", "Tarea", "UAT2 - Regresión, día típico y cierre de mes", "Usuarios clave", "Casos UAT2 ejecutados", "4.3", 0, 2),
    ("4.7", "Tarea", "Control cruzado de UAT contra la auditoría: cada caso OK tiene evidencia del usuario que lo probó (comprobantes y operaciones)", "Líder de pruebas", "Informe de evidencia por usuario y caso", "4.3", 0, 5),
    ("4.6", "Tarea", "Aceptación formal por negocio", "Líderes de negocio", "Actas de aceptación firmadas", "4.5", 0, 1),
    ("H4", "Hito", "Hito H4: UAT aprobada", "Comité de dirección", "", "4.6", 0, 0),
    ("F5", "Fase", "Fase 5 - Preparación de la salida"),
    ("5.1", "Tarea", f"Capacitación de usuarios finales ({VOL['usuarios_anio']} usuarios activos, {VOL['sucursales']} sucursales)", "Usuarios clave / Proveedor", "Usuarios capacitados y con acceso", "H3", 2, 5),
    ("5.2", "Tarea", "Preparación de producción (entorno, integraciones productivas, certificados ARCA)", "TH Tecnología", "Producción lista", "H3", 0, 5),
    ("5.3", "Tarea", "Mock 3 de migración: ensayo general del cutover con tiempos", "Equipo de datos", "Cutover ensayado y cronometrado", "4.3", 0, 2),
    ("5.4", "Tarea", "Plan de cutover y contingencia aprobado", "PM TH", "Plan de cutover firmado", "4.5", 0, 1),
    ("5.5", "Tarea", "Depuración final de maestros (productores, artículos, campos, cuentas) sobre ALG productivo, con las reglas de los mocks", "Equipo de datos / Usuarios clave", "Maestros depurados en ALG", "5.3", 0, 5),
    ("H5", "Hito", "Hito H5: decisión Go / No-Go", "Comité de dirección", "", "H4", 0, 0),
    ("F6", "Fase", "Fase 6 - Puesta en marcha"),
    ("6.1", "Tarea", "Congelamiento de maestros en ALG y corte de operaciones al 30/09", "Usuarios clave / Datos", "ALG congelado y pendientes identificados", "5.5", 0, 1),
    ("6.2", "Tarea", "Migración final de maestros y partidas abiertas al 30/09, conciliación y habilitación de usuarios", "Equipo de datos", "Saldos conciliados y firmados", "5.5", 0, 1),
    ("H6", "Hito", "Hito H6: salida en vivo (01/10)", "Sponsor", "", "6.2", 0, 0),
    ("F7", "Fase", "Fase 7 - Soporte post-salida (hypercare)"),
    ("7.1", "Tarea", "Soporte intensivo: mesa de ayuda y soporte en sucursales de mayor volumen", "Proveedor / TH Tecnología", "Incidentes atendidos según SLA", "H6", 0, 6),
    ("7.2", "Tarea", "Cierre de septiembre en ALG y primer cierre mensual (octubre) en el nuevo sistema", "Contabilidad / Impuestos", "Cierre del primer mes", "H6", 3, 2),
    ("7.3", "Tarea", "ALG en modo consulta y conciliación paralela de saldos", "Usuarios clave", "Conciliación sin diferencias", "H6", 0, 8),
    ("7.4", "Tarea", "Cierre del proyecto y traspaso a soporte", "PM TH", "Acta de cierre y lecciones aprendidas", "7.1", 2, 1),
    ("H7", "Hito", "Hito H7: proyecto cerrado", "Sponsor", "", "7.4", 0, 0),
]
ws = wb.create_sheet("Plan de Trabajo")
titulo(ws, "Plan de trabajo de la implementación",
       "Cargar predecesora, desfase y duración (semanas). Inicio y fin se calculan; el Gantt se pinta solo. Fases en verde oscuro, hitos en amarillo.")
SEM = 72
HDR = ["ID", "Tipo", "Fase / tarea / hito", "Responsable", "Entregable", "Predecesora", "Desfase (sem)", "Duración (sem)",
       "Inicio", "Fin", "Estado", "% avance"]
R0 = 4
tabla(ws, HDR, [], [6, 7, 52, 22, 30, 10, 8, 8, 11, 11, 12, 8], r0=R0, freeze=False, filtro=False)
G0 = len(HDR) + 1
for k in range(SEM):
    col = G0 + k
    c = ws.cell(row=R0, column=col, value=f"={P_INICIO}+{7 * k}")
    c.number_format = "dd/mm"
    c.font = Font(name=F, size=7, bold=True, color="FFFFFF")
    c.fill, c.alignment = H_FILL, Alignment(text_rotation=90, horizontal="center")
    ws.column_dimensions[get_column_letter(col)].width = 2.6
ws.row_dimensions[R0].height = 40
fases = {}
r = R0 + 1
for t in TAREAS:
    if t[1] == "Fase":
        fases[t[0]] = r
    r += 1
fin_fase = {}
ids = [t[0] for t in TAREAS]
for i, t in enumerate(TAREAS):
    if t[1] == "Fase":
        j = i + 1
        while j < len(TAREAS) and TAREAS[j][1] != "Fase":
            j += 1
        fin_fase[t[0]] = R0 + j  # última fila de la fase
r = R0 + 1
LAST = R0 + len(TAREAS)
for t in TAREAS:
    if t[1] == "Fase":
        vals = [t[0], "Fase", t[2], "", "", "", "", "", f"=MIN(I{r + 1}:I{fin_fase[t[0]]})", f"=MAX(J{r + 1}:J{fin_fase[t[0]]})", "", ""]
    else:
        idt, tipo, nom, resp, ent, pred, des, dur = t
        ini = (f"=IF(F{r}=\"\",{P_INICIO}+7*G{r},INDEX($J${R0 + 1}:$J${LAST},MATCH(F{r},$A${R0 + 1}:$A${LAST},0))"
               f"+IF(H{r}=0,0,3)+7*G{r})")
        fin = f"=IF(H{r}=0,I{r},I{r}+7*H{r}-3)"
        vals = [idt, tipo, nom, resp, ent, pred, des, dur, ini, fin, "Pendiente" if tipo == "Tarea" else "", 0 if tipo == "Tarea" else ""]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=r, column=j, value=v)
        c.font, c.alignment, c.border = B_FONT, WRAP, BRD
        if j in (9, 10):
            c.number_format = DMY
        if j == 12:
            c.number_format = "0%"
        if t[1] == "Fase":
            c.fill, c.font = FASE_FILL, BB_FONT
        elif j in (6, 7, 8, 11, 12):
            c.fill = INP
        elif t[1] == "Hito":
            c.font = Font(name=F, size=9, bold=True)
    for k in range(SEM):
        ws.cell(row=r, column=G0 + k).border = Border(left=Side(style="hair", color="DDDDDD"), bottom=Side(style="hair", color="DDDDDD"))
    r += 1
lista(ws, R0 + 1, "K", ["Pendiente", "En curso", "Terminada", "Atrasada", "Bloqueada"], len(TAREAS))
semaforo(ws, f"K{R0 + 1}:K{LAST}", verdes=["Terminada"], amarillos=["En curso"], rojos=["Atrasada", "Bloqueada"])
g1, g2 = get_column_letter(G0), get_column_letter(G0 + SEM - 1)
rng = f"{g1}{R0 + 1}:{g2}{LAST}"
ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND($B{R0 + 1}="Hito",{g1}${R0}<=$J{R0 + 1},{g1}${R0}+6>=$I{R0 + 1})'],
                                               fill=PatternFill("solid", fgColor=AMARILLO), stopIfTrue=True))
ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND($B{R0 + 1}="Fase",{g1}${R0}<=$J{R0 + 1},{g1}${R0}+6>=$I{R0 + 1})'],
                                               fill=PatternFill("solid", fgColor=VERDE_OSC), stopIfTrue=True))
ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND({g1}${R0}<=$J{R0 + 1},{g1}${R0}+6>=$I{R0 + 1})'],
                                               fill=PatternFill("solid", fgColor=VERDE)))
ws.freeze_panes = ws.cell(row=R0 + 1, column=4)


def fecha_tarea(idt, col="I"):
    return f"INDEX({PT}${col}:${col},MATCH(\"{idt}\",{PT}$A:$A,0))"


# =================================================================== Implementación
ws = wb.create_sheet("Implementación")
titulo(ws, "Plan de implementación", "Estrategia de salida, ventana recomendada, criterios Go / No-Go y contingencia.")
r = seccion(ws, 4, "1. Estrategia de salida")
estr = [
    ("Modalidad", "Salida única (big bang) del núcleo: Granos, Insumos, Logística, Combustible, SS.AA., Compras, Créditos y Finanzas, Contabilidad e Impuestos.",
     "Todos los negocios comparten cuenta corriente, stock, cuenta de kilos y contabilidad. Salir por olas obliga a construir interfaces temporales ALG - nuevo ERP y a conciliar dos sistemas.", "Comité de dirección"),
    ("Fecha", "Primer día hábil de un mes de bajo volumen, después del cierre del mes anterior en ALG. Recomendado: octubre o noviembre; alternativa: febrero.",
     "Abril a junio (cosecha gruesa) y diciembre son los meses de mayor volumen. Octubre y noviembre son los más bajos y el soporte post-salida termina antes de diciembre.", "Comité de dirección"),
    ("Qué se migra", "Maestros, saldos y pendientes al cierre del mes anterior (ver hoja Migración).",
     "Reduce el volumen y el riesgo de la migración; el histórico no aporta a la operación diaria.", "Equipo de datos / Contabilidad"),
    ("Histórico", "ALG queda en modo consulta al menos 12 meses (auditorías, reclamos, AFIP/ARCA). Evaluar un repositorio de consulta (data warehouse).",
     "El histórico de comprobantes, asientos y auditoría pesa más de 15 GB en el export.", "TH Tecnología"),
    ("Integraciones", "Todas las integraciones productivas listas el día D: ARCA/AFIP (CAE, CPE, WSLPG), ARBA, SENASA, bancos, SiloHub, entregadores, balanzas.",
     "SiloHub hace casi 2 millones de consultas por año y los usuarios de servicio (AUTOMATIZACION, SILOHUB, ALGORITMO, DESATENDIDO) operan todos los días.", "TH Tecnología"),
    ("Usuarios y sucursales", f"{VOL['usuarios_anio']} usuarios activos en 2025 en {VOL['sucursales']} sucursales. Soporte presencial las dos primeras semanas en las sucursales de mayor volumen.",
     f"En la hora pico de 2025 operaron {VOL['usuarios_hora']} usuarios distintos.", "PM TH"),
    ("Congelamiento", "Desde D-10 no se crean comprobantes, cuentas ni parámetros nuevos en ALG salvo urgencias aprobadas; D-2 a D-1 ALG solo consulta.",
     "Evita diferencias entre los maestros migrados y los vigentes.", "Líderes de negocio"),
]
r = tabla(ws, ["Aspecto", "Definición propuesta", "Fundamento", "Decide"], estr, [22, 60, 60, 22], r0=r, freeze=False, filtro=False)
r = seccion(ws, r + 2, "2. Ventana de salida: volumen mensual de transacciones de negocio en ALG (2025)")
r_vent = r
tabla(ws, ["Mes", "Transacciones", "Usuarios", "Lectura"], [], r0=r, freeze=False, filtro=False)
lect = {3: "Cosecha gruesa (pico)", 4: "Cosecha gruesa", 5: "Cosecha gruesa", 11: "Cosecha fina y cierre de año (pico)",
        9: "Bajo volumen: recomendado", 10: "Menor volumen del año: recomendado", 1: "Bajo volumen: alternativa"}
for m in range(12):
    vals = [MESES[m], VOL["meses"][m], VOL["usuarios_mes"][m], lect.get(m, "")]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=r + 1 + m, column=j, value=v)
        c.font, c.border = B_FONT, BRD
        if j == 2:
            c.number_format = "#,##0"
ch = BarChart()
ch.type, ch.style = "col", 10
ch.title = "Transacciones de negocio por mes (ALG 2025)"
ch.add_data(Reference(ws, min_col=2, min_row=r, max_row=r + 12), titles_from_data=True)
ch.set_categories(Reference(ws, min_col=1, min_row=r + 1, max_row=r + 12))
ch.series[0].graphicalProperties.solidFill = VERDE
ch.series[0].graphicalProperties.line.solidFill = VERDE
ch.legend = None
ch.roundedCorners = False
ch.title.overlay = False
ch.x_axis.delete = False
ch.y_axis.delete = False
ch.y_axis.numFmt = "#,##0"
ch.height, ch.width = 7.5, 16
ws.add_chart(ch, f"E{r}")
r = r + 14
nota = (f"Además del mes, importa el día: los días 27 a 31 concentran el {VOL['fin_de_mes_pct']:.0%} de las transacciones del año "
        f"(procesos de cierre). El día de mayor volumen fue el {VOL['pico_dia_fecha']} con {VOL['pico_dia']:,} transacciones. "
        "Por eso el cutover se hace después del cierre del mes en ALG y la salida es el primer día hábil del mes siguiente.").replace(",", ".")
c = ws.cell(row=r, column=1, value=nota)
c.font, c.alignment = N_FONT, WRAP
ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
ws.row_dimensions[r].height = 40
r = seccion(ws, r + 2, "3. Criterios Go / No-Go (comité en el hito H5)")
gng = [
    ("UAT aprobada y firmada por todos los negocios", "100% de actas firmadas", "Líderes de negocio"),
    ("Defectos abiertos", "0 críticos y 0 altos; medios con fecha y alternativa operativa", "Líder de pruebas"),
    ("Ciclos E2E", "Todos los ciclos E2E en alcance OK en UAT (Siembras Asociadas queda fuera por defecto)", "Líder de pruebas"),
    ("Evidencia de UAT", "Cada caso UAT OK tiene evidencia en la auditoría del usuario que lo probó (control cruzado, tarea 4.7)", "Líder de pruebas"),
    ("Migración ensayada (mock 3)", "Saldos conciliados 100% y tiempo de cutover dentro de la ventana", "Equipo de datos"),
    ("Integraciones productivas", "ARCA/AFIP, ARBA, SENASA, bancos, SiloHub y entregadores probados contra producción u homologación", "TH Tecnología"),
    ("Usuarios", "100% de usuarios con rol asignado y capacitación aprobada", "RR.HH. / PM TH"),
    ("Rendimiento", "Pruebas de volumen de IT3 dentro de los objetivos (hoja Plan IT)", "TH Tecnología"),
    ("Soporte", "Mesa de ayuda, guardias y soporte en sucursales definidos", "PM TH"),
    ("Contingencia", "Plan de vuelta atrás aprobado y probado en el ensayo", "PM TH"),
]
r0g = r
r = tabla(ws, ["Criterio", "Umbral", "Responsable", "Estado"], [g + ("Pendiente",) for g in gng], r0=r, input_cols=(4,), freeze=False, filtro=False)
lista(ws, r0g + 1, "D", ["Pendiente", "Cumple", "No cumple"], len(gng))
semaforo(ws, f"D{r0g + 1}:D{r}", verdes=["Cumple"], rojos=["No cumple"])
c = ws.cell(row=r + 1, column=1, value="Decisión sugerida")
c.font = BB_FONT
c = ws.cell(row=r + 1, column=2, value=f'=IF(COUNTIF(D{r0g + 1}:D{r},"Cumple")={len(gng)},"GO",IF(COUNTIF(D{r0g + 1}:D{r},"No cumple")>0,"NO-GO","Pendiente"))')
c.font = Font(name=F, bold=True, size=11, color=VERDE_OSC)
r = seccion(ws, r + 3, "4. Contingencia y vuelta atrás")
cont = [
    ("Antes de D (ensayo o migración final falla)", "Se posterga la salida al mes siguiente; ALG sigue operando sin cambios.", "Comité de dirección"),
    ("D a D+2 (falla grave sin solución)", "Vuelta atrás: se reabre ALG y se recargan en ALG los comprobantes emitidos en el nuevo sistema (registro diario de lo emitido).", "PM TH"),
    ("Desde D+3", "No hay vuelta atrás: se resuelve con alternativas operativas y prioridad crítica del proveedor.", "PM TH / Proveedor"),
    ("Caída de una integración fiscal (CAE, CPE, WSLPG)", "Procedimiento de contingencia de ARCA (comprobantes de respaldo) y carga posterior.", "Impuestos / TH Tecnología"),
]
tabla(ws, ["Situación", "Acción", "Decide"], cont, r0=r, freeze=False, filtro=False)
ws.column_dimensions["A"].width = 30

# =================================================================== Migración
MIG = [
    ("Maestro", "Productores, clientes y proveedores", "Créditos / Impuestos", ["productores", "clientes_proveedores", "padron_sisa"],
     "Entidades con movimientos desde 07/2024 o con saldo distinto de cero", "Cantidad por tipo; CUIT único; condición de IVA, ganancias e IIBB contra padrón"),
    ("Maestro", "Campos, lotes, actividades y distancias", "SS.AA. / Logística", ["campos", "campos_lotes", "actividades_campos", "campos_distancias"],
     "Campos activos en la campaña en curso", "Hectáreas por campo y lote iguales a ALG"),
    ("Maestro", "Sociedades y participaciones de socios", "SS.AA.", ["sociedades", "sociedades_participaciones"], "Sociedades vigentes", "Suma de participaciones = 100%"),
    ("Maestro", "Artículos, rubros, partidas y listas de precios", "Insumos", ["articulos", "articulos_partidas", "articulos_precios", "lista_precios", "articulos_regimenes", "articulos_cuentas"],
     "Artículos con stock o movimiento en los últimos 18 meses", "Cantidad por rubro; cuentas contables y régimen asignados"),
    ("Maestro", "Especies, cosechas, rubros de análisis y tablas de humedad", "Granos", ["tabla_humedad", "rubros_analisis", "condiciones_especie", "especies (no exportada)", "especies_cosechas (no exportada)"],
     "Todas las especies vigentes", "Mermas por humedad iguales a ALG para cada especie"),
    ("Maestro", "Plantas, silos y depósitos", "Granos / Insumos", ["plantas", "plantas_silos", "depositos (no exportada)"], "Plantas y depósitos activos", "Capacidad y ubicación"),
    ("Maestro", "Plan de cuentas, centros de costo y agrupaciones", "Contabilidad", ["cuentas (no exportada)", "centros_costos", "agrupaciones_contables_ctas", "subrubros_cuentas"],
     "Plan de cuentas nuevo con tabla de equivalencias", "Toda cuenta de ALG con saldo tiene equivalente"),
    ("Maestro", "Impuestos, regímenes y alícuotas", "Impuestos", ["impuestos_regimenes", "impuestos_regimenes_cuentas", "regimenes_escalas", "alicuotas_iva"],
     "Regímenes vigentes", "Cálculo de retenciones de prueba igual a ALG"),
    ("Maestro", "Bancos, cuentas bancarias y chequeras", "Créditos y Finanzas", ["bancos", "cuentas_bancarias (no exportada)", "chequeras"], "Cuentas activas", "Saldo por cuenta bancaria"),
    ("Maestro", "Transportistas y tarifas de flete", "Logística", ["tarifas_fletes", "valores_tarifas_fletes", "condiciones_flete"], "Tarifas vigentes", "Liquidación de flete de prueba igual a ALG"),
    ("Maestro", "Usuarios y roles", "Seguridad TH", ["usuarios", "usuarios_grupos", "roles", "grupos_tareas"],
     "No se migran: se crean según la nueva matriz de roles", "Todo usuario activo tiene rol; usuarios de servicio definidos"),
    ("Saldo", "Cuentas corrientes en pesos y dólares (comprobantes pendientes)", "Créditos y Finanzas", ["movimientos_ctas_ctes", "historico_comp_cv_cta_cte", "historico_c_tesoreria_cta_cte"],
     "Comprobantes con saldo pendiente al cierre", "Saldo por entidad y moneda = ALG = mayor contable"),
    ("Saldo", "Cuenta corriente de kilos por productor, especie y cosecha", "Granos", ["movimientos_cc_kilos", "cabecera_cc_kilos", "cabecera_disp_kilos"],
     "Saldos distintos de cero al cierre", "Kilos por productor, especie y cosecha = ALG"),
    ("Saldo", "Stock de granos por planta y silo", "Granos", ["movimientos_plantas", "stock_disponible"], "Stock físico al cierre", "Kilos por planta y especie = ALG y = recuento físico"),
    ("Saldo", "Stock de insumos por depósito y partida", "Insumos", ["articulos_partidas_depositos", "stock_disponible"], "Stock al cierre, con costo", "Unidades y valorización por depósito = ALG"),
    ("Saldo", "Saldos contables de apertura", "Contabilidad", ["asientos", "asientos_detalle"], "Balance de sumas y saldos al cierre", "Balance de apertura = balance de cierre de ALG"),
    ("Saldo", "Bancos: partidas pendientes de conciliar", "Créditos y Finanzas", ["resumen_bancario", "resumen_bancario_detalle"], "Partidas no conciliadas al cierre", "Conciliación de cada cuenta"),
    ("Saldo", "Cheques en cartera y emitidos no debitados (incluye E-Cheq)", "Créditos y Finanzas", ["cheques (no exportada)", "cheques_anulados"], "Cheques vivos al cierre", "Cantidad e importe por estado"),
    ("Pendiente", "Contratos y confirmaciones abiertas (a entregar, fijar o liquidar)", "Granos", ["comprobantes_contratos", "comprobantes_contratos_detalle", "aplicaciones", "contratos (no exportada)"],
     "Contratos con saldo de kilos, fijación o liquidación pendiente", "Kilos y precios pendientes por contrato = ALG"),
    ("Pendiente", "Órdenes de compra, pedidos y remitos sin facturar", "Insumos / Compras", ["historico_comp_cv", "historico_comp_cv_articulos", "ins_cont_marg_orig_pend_fact_v"],
     "Comprobantes con saldo pendiente de recibir o facturar", "Cantidades pendientes por comprobante = ALG"),
    ("Pendiente", "Cartas de porte y certificados 1116 en curso", "Granos", ["cartas_de_porte", "interfaz_entregadores", "historico_1116a"],
     "CPE sin descarga o sin aplicar y certificados sin liquidar", "Cantidad y kilos por estado = ALG y = ARCA"),
    ("Pendiente", "Campañas SS.AA. en curso (costos imputados)", "SS.AA.", ["historico_comp_campo", "historico_comp_campo_articulos", "historico_comp_campo_participa"],
     "Campañas abiertas", "Costo acumulado por campo y actividad = ALG"),
    ("Pendiente", "Retenciones y percepciones del período no presentado", "Impuestos", ["retenciones_percepciones", "libros_iva"],
     "Movimientos del mes en curso o no declarados", "Totales por régimen = ALG"),
    ("Histórico", "Comprobantes, asientos y auditoría históricos", "TH Tecnología", ["historico_comp_cv", "asientos_detalle", "transacciones_auditoria"],
     "No se migran: ALG en modo consulta o repositorio de consulta", "Acceso de consulta verificado"),
]
ws = wb.create_sheet("Migración")
titulo(ws, "Objetos de migración", "Tablas de ALG de origen según Tablas_DB; las marcadas 'no exportada' hay que pedirlas. Tamaño = suma del export de las tablas listadas.")
rows = []
for i, (tipo, obj, neg, tabs, crit, val) in enumerate(MIG, 1):
    mb = sum(TAB_MB.get(t, 0) or 0 for t in tabs)
    rows.append([f"MIG-{i:02d}", tipo, obj, neg, ", ".join(tabs), round(mb, 1), crit, val,
                 "Sí" if tipo == "Maestro" else "No", "Sí" if tipo != "Histórico" else "No", "Sí" if tipo != "Histórico" else "No", "", "Pendiente"])
r = tabla(ws, ["ID", "Tipo", "Objeto", "Responsable de negocio", "Tablas ALG de origen", "Tamaño export (MB)", "Criterio de selección",
               "Validación / conciliación", "Mock 1", "Mock 2", "Mock 3 y final", "Responsable de datos", "Estado"],
          rows, [8, 10, 34, 20, 40, 10, 34, 40, 7, 7, 9, 16, 12], r0=4, input_cols=(12, 13))
lista(ws, 5, "M", ["Pendiente", "En curso", "Conciliado", "Con diferencias"], len(rows))
semaforo(ws, f"M5:M{r}", verdes=["Conciliado"], amarillos=["En curso"], rojos=["Con diferencias"])

# =================================================================== Cutover
CUT = [
    (-45, "Preparación", "Confirmar fecha de salida y ventana de congelamiento con todos los negocios", "PM TH"),
    (-30, "Preparación", "Comunicación a usuarios, clientes, proveedores y bancos sobre el cambio de sistema", "PM TH / Comercial"),
    (-30, "Preparación", "Alta de puntos de venta y certificados en ARCA para el nuevo sistema", "Impuestos / TH Tecnología"),
    (-21, "Preparación", "Mock 3: ensayo general con tiempos de cada paso", "Equipo de datos"),
    (-14, "Preparación", "Usuarios finales creados con su rol y capacitación aprobada", "Seguridad TH / RR.HH."),
    (-10, "Congelamiento", "Congelar maestros y parametrización en ALG (solo urgencias aprobadas)", "Líderes de negocio"),
    (-7, "Congelamiento", "Migrar maestros definitivos (depurados sobre ALG productivo) y validarlos", "Equipo de datos"),
    (-3, "Cierre ALG", "Últimas facturaciones y liquidaciones del mes en ALG; pendientes identificados para migrar", "Usuarios clave"),
    (-1, "Cierre ALG", "Corte de ALG al 30/09: pasa a solo consulta; desactivar usuarios de servicio e integraciones de ALG", "TH Tecnología"),
    (-1, "Migración", "Extraer saldos, stock y partidas abiertas al 30/09 de ALG", "Equipo de datos"),
    (-1, "Migración", "Cargar saldos, stock y pendientes en el nuevo sistema", "Equipo de datos"),
    (-1, "Migración", "Conciliar saldos (cuentas corrientes, kilos, stock, bancos, contable) y firmar", "Usuarios clave / Contabilidad"),
    (-1, "Go-live", "Activar integraciones productivas (ARCA, ARBA, SENASA, bancos, SiloHub, entregadores, balanzas)", "TH Tecnología"),
    (0, "Go-live", "Salida en vivo: habilitar usuarios y emitir el primer comprobante de cada tipo por negocio", "Usuarios clave"),
    (0, "Go-live", "Control del primer ingreso a planta, primera CPE, primera factura con CAE y primer pago", "Líder de pruebas"),
    (1, "Hypercare", "Reunión diaria de incidentes (D+1 a D+15)", "PM TH"),
    (2, "Hypercare", "Fin de la ventana de vuelta atrás: decisión de continuar", "Comité de dirección"),
    (5, "Hypercare", "Conciliación de la primera semana contra los saldos iniciales", "Contabilidad"),
    (10, "Hypercare", "Cierre contable de septiembre en ALG (diferencia de cambio, asientos) con el corte del 30/09", "Contabilidad"),
    (15, "Hypercare", "Revisión de SLA de incidentes y pase a reunión semanal", "PM TH"),
    (33, "Hypercare", "Primer cierre mensual contable e impositivo en el nuevo sistema", "Contabilidad / Impuestos"),
    (45, "Hypercare", "Primeras declaraciones juradas (IVA, IIBB, retenciones) desde el nuevo sistema", "Impuestos"),
    (60, "Cierre", "Fin del soporte intensivo y traspaso a soporte normal", "PM TH"),
]
ws = wb.create_sheet("Cutover")
titulo(ws, "Plan de cutover y soporte post-salida", "D = fecha objetivo de salida (hoja Parámetros). La fecha de cada actividad se calcula sola.")
rows = []
for i, (d, et, act, resp) in enumerate(CUT, 1):
    rows.append([f"CUT-{i:02d}", et, f"D{d:+d}" if d else "D", d, None, act, resp, "Pendiente", ""])
r = tabla(ws, ["ID", "Etapa", "Momento", "Días desde D", "Fecha", "Actividad", "Responsable", "Estado", "Observaciones"],
          rows, [8, 14, 8, 8, 11, 70, 26, 12, 30], r0=4, input_cols=(4, 8, 9))
for i in range(len(rows)):
    c = ws.cell(row=5 + i, column=5, value=f"={P_SALIDA}+D{5 + i}")
    c.number_format, c.font, c.border = DMY, B_FONT, BRD
lista(ws, 5, "H", ["Pendiente", "En curso", "Hecho", "Con problemas"], len(rows))
semaforo(ws, f"H5:H{r}", verdes=["Hecho"], amarillos=["En curso"], rojos=["Con problemas"])

# =================================================================== Estrategia de Pruebas
ws = wb.create_sheet("Estrategia de Pruebas")
titulo(ws, "Estrategia de pruebas: IT y UAT")
comp = [
    ("Objetivo", "Verificar que el sistema configurado funciona de punta a punta, con integraciones, datos migrados y volumen real.",
     "Que cada negocio confirme que el sistema le permite operar y lo acepte formalmente."),
    ("Ejecuta", "Equipo de proyecto: TH Tecnología, consultores del proveedor y analistas de prueba.", "Usuarios clave de cada negocio (los responsables de cada caso en la Base de Casos de Uso)."),
    ("Acompaña", "Usuarios clave como consulta.", "Consultores del proveedor y líder de pruebas."),
    ("Entorno", "Entorno IT (copia de configuración, datos de prueba DP-01 a DP-90; en IT3, datos del mock 2).", "Entorno UAT con datos del mock 2 (maestros y saldos reales migrados)."),
    ("Fuente de casos", "Script de Prueba v1 (actualizado desde el v0): pruebas verticales, 13 ciclos E2E, negativos y controles, integraciones.",
     "Ciclos E2E, casos de prioridad Alta y Media de cada negocio y escenarios de día típico y cierre de mes."),
    ("Ciclos", "IT1 funcional por proceso, IT2 integrada E2E, IT3 regresión, migración y rendimiento.", "UAT1 escenarios por negocio y E2E; UAT2 regresión, día típico y cierre de mes."),
    ("Criterio de entrada", "Versión instalada en IT con prueba unitaria del proveedor; parametrización completa; datos de prueba cargados; roles configurados.",
     "Salida de IT aprobada; usuarios clave capacitados; mock 2 conciliado; agenda y guiones entregados."),
    ("Criterio de salida", "100% de casos IT1 e IT2 ejecutados; al menos 95% OK; 0 defectos críticos y altos abiertos; 13 E2E OK; interfaces y rendimiento dentro de objetivo.",
     "Por negocio: al menos 95% OK, 100% de E2E OK, 0 críticos y altos abiertos, acta de aceptación firmada."),
    ("Entregables", "Casos IT ejecutados con evidencia, registro de defectos, informe de cierre de IT.", "Casos UAT ejecutados con evidencia, actas de aceptación por negocio."),
    ("Evidencia", "Número de comprobante, captura o reporte en la columna de evidencia de cada caso.", "Igual que IT, más la firma del usuario clave."),
]
r = tabla(ws, ["Aspecto", "IT - Pruebas integrales", "UAT - Aceptación de usuarios"], comp, [22, 70, 70], r0=3, freeze=False, filtro=False)
r = seccion(ws, r + 2, "Severidad de defectos y tiempos de respuesta")
sev = [
    ("Crítica", "Bloquea un proceso sin alternativa, genera datos fiscales o contables incorrectos, o compromete la seguridad.", "4 horas", "1 día hábil", "Sí"),
    ("Alta", "Resultado incorrecto en importes, kilos, stock o impuestos, o proceso con alternativa costosa.", "1 día hábil", "3 días hábiles", "Sí"),
    ("Media", "Funcionalidad secundaria con alternativa razonable.", "2 días hábiles", "Antes del siguiente ciclo", "No, con plan"),
    ("Baja", "Textos, estética o usabilidad.", "5 días hábiles", "Plan posterior a la salida", "No"),
]
r = tabla(ws, ["Severidad", "Definición", "Respuesta", "Solución", "Impide salir de IT / UAT"], sev, r0=r, freeze=False, filtro=False)
ws.column_dimensions["D"].width = 22
ws.column_dimensions["E"].width = 16
r = seccion(ws, r + 2, "Circuito de un defecto")
circ = [("1. Nuevo", "El tester lo registra en la hoja Defectos con el caso, la evidencia y la severidad."),
        ("2. Asignado", "El líder de pruebas confirma la severidad y lo asigna (proveedor, TH Tecnología, datos o negocio)."),
        ("3. Resuelto", "El responsable lo corrige y lo instala en el entorno de prueba."),
        ("4. Re-test", "El tester vuelve a ejecutar el caso. Si pasa, Cerrado; si no, vuelve a Asignado."),
        ("5. Cerrado / Rechazado", "Rechazado solo si no es un defecto (por ejemplo, error de datos o de uso); queda la justificación.")]
tabla(ws, ["Estado", "Qué pasa"], circ, r0=r, freeze=False, filtro=False)

# =================================================================== Casos IT
casos_it = []
for c in CU:
    idn = str(c["id N1"])
    v0 = c["En Script v0"] == "Sí"
    if idn in ("T.01", "T.03"):
        ciclo = "IT2"
    elif v0:
        ciclo = "IT1"
    elif c["Clase de caso"] == "Negativo / control":
        ciclo = "IT2"
    else:
        ciclo = "IT3"
    regr = "Sí" if (ciclo == "IT1" and c["Prioridad"] == "Alta" and
                    (c["Clase de caso"] != "Combinatorio" or c["ID CU"].endswith("-001"))) else "No"
    if str(c.get("Alcance") or "").startswith("Fuera"):  # visible, pero fuera del plan por defecto
        ciclo, regr = "Fuera de alcance", "No"
    casos_it.append([c["ID CU"], PV_X_CU.get(c["ID CU"], ""), c["Negocio"], idn, c["Nivel 1"], c["Acción / Funcionalidad"],
                     c["Clase de caso"], c["Escenario"], c["Prioridad"], ciclo, regr])
for cid, (nom, neg) in CICLOS_E2E.items():
    n = sum(1 for p in E2E if p["Ciclo"] == cid)
    fuera = NEG_E2E.get(neg, neg) == "SS.AA."
    casos_it.append([cid, "E2E (Horizontal)", NEG_E2E.get(neg, neg), "E2E", nom, f"Ciclo E2E completo ({n} pasos)", "E2E", "", "Alta",
                     "Fuera de alcance" if fuera else "IT2", "No" if fuera else "Sí"])
ws = wb.create_sheet("Casos IT")
titulo(ws, "Casos IT", "Asignación de cada caso a un ciclo IT. IT3 re-ejecuta como regresión los marcados 'Regresión IT3'.")
HIT = ["ID caso", "ID prueba v0", "Negocio", "id N1", "Nivel 1", "Acción / funcionalidad", "Clase", "Escenario", "Prioridad", "Ciclo IT",
       "Regresión IT3", "Ejecutor", "Estado", "Fecha", "Nº evidencia", "Nº defecto"]
for row in casos_it:
    row += ["", "Pendiente", None, "", ""]
N_IT = tabla(ws, HIT, casos_it, [16, 12, 16, 7, 30, 36, 13, 40, 9, 8, 9, 14, 11, 11, 14, 11], r0=4, input_cols=(10, 11, 12, 13, 14, 15, 16))
lista(ws, 5, "J", ["IT1", "IT2", "IT3", "Fuera de alcance"], len(casos_it))
lista(ws, 5, "K", ["Sí", "No"], len(casos_it))
EST = ["Pendiente", "OK", "Error", "Bloqueado", "N/A"]
lista(ws, 5, "M", EST, len(casos_it))
semaforo(ws, f"M5:M{N_IT}", verdes=["OK"], amarillos=["Bloqueado"], rojos=["Error"])
for i in range(5, N_IT + 1):
    ws.cell(row=i, column=14).number_format = DMY
CIT = "'Casos IT'!"
rngIT = lambda col: f"{CIT}${col}$5:${col}${N_IT}"
cnt_it = Counter(r[9] for r in casos_it)
cnt_regr = sum(1 for r in casos_it if r[10] == "Sí")

# =================================================================== Plan IT
ws = wb.create_sheet("Plan IT")
titulo(ws, "Plan de pruebas integrales (IT)", "Fechas tomadas del Plan de Trabajo; conteos tomados de la hoja Casos IT.")
r = seccion(ws, 4, "1. Ciclos")
ciclos = [
    ("IT1", "Funcional por proceso", "3.1", "Cada acción de cada proceso N1 funciona con sus variantes (moneda, condición, especie, rubro, circuito) y sus validaciones.",
     "Pruebas verticales del Script de Prueba (salvo seguridad e integraciones).", f'=COUNTIFS({rngIT("J")},"IT1")'),
    ("IT2", "Integrada (E2E)", "3.3", "Los 13 circuitos de punta a punta, las interfaces externas, la seguridad (roles, segregación) y los controles negativos.",
     "13 ciclos E2E, casos de T.01 y T.03 y negativos fuera del v0.", f'=COUNTIFS({rngIT("J")},"IT2")'),
    ("IT3", "Regresión, migración y rendimiento", "3.5", "Que lo corregido no rompió nada, que el sistema opera con los datos del mock 2 y que soporta el volumen real de ALG.",
     "Casos fuera del v0 + regresión de prioridad Alta + pruebas de volumen y cierre de mes.", f'=COUNTIFS({rngIT("J")},"IT3")+COUNTIFS({rngIT("K")},"Sí")'),
]
rows = []
for cid, nom, tid, obj, fuente, n in ciclos:
    rows.append([cid, nom, obj, fuente, n, None, None, None, None])
r0c = r
r = tabla(ws, ["Ciclo", "Nombre", "Objetivo", "Casos", "# casos", "Inicio", "Fin", "Días de ejecución estimados", "Días disponibles"], rows,
          [9, 22, 60, 50, 9, 11, 11, 12, 11], r0=r, freeze=False, filtro=False)
for i, (cid, nom, tid, *_r) in enumerate(ciclos):
    rr = r0c + 1 + i
    ws.cell(row=rr, column=6, value=f"={fecha_tarea(tid, 'I')}").number_format = DMY
    ws.cell(row=rr, column=7, value=f"={fecha_tarea(tid, 'J')}").number_format = DMY
    ws.cell(row=rr, column=8, value=f"=ROUNDUP(E{rr}/({P_PROD_IT}*{P_TESTERS}),0)")
    ws.cell(row=rr, column=9, value=f"=NETWORKDAYS(F{rr},G{rr})")
    for col in range(6, 10):
        ws.cell(row=rr, column=col).font, ws.cell(row=rr, column=col).border = B_FONT, BRD
ws.conditional_formatting.add(f"H{r0c + 1}:H{r}", FormulaRule(formula=[f"H{r0c + 1}>I{r0c + 1}"], fill=PatternFill("solid", fgColor="F8CBAD")))
c = ws.cell(row=r + 1, column=1, value="Si los días estimados superan los disponibles (rojo), sumar testers en Parámetros o alargar el ciclo en el Plan de Trabajo.")
c.font = N_FONT
r = seccion(ws, r + 3, "2. Casos por negocio y ciclo")
r0n = r
hdr = ["Negocio", "IT1", "IT2", "IT3", "Regresión IT3", "Total ejecuciones", "Ejecutados", "OK", "Error", "% ejecutado", "% OK"]
tabla(ws, hdr, [], r0=r, freeze=False, filtro=False)
for i, neg in enumerate(NEGOCIOS):
    rr = r + 1 + i
    vals = [neg,
            f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("J")},"IT1")', f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("J")},"IT2")',
            f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("J")},"IT3")', f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("K")},"Sí")',
            f"=SUM(B{rr}:E{rr})", f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("M")},"<>Pendiente")',
            f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("M")},"OK")', f'=COUNTIFS({rngIT("C")},$A{rr},{rngIT("M")},"Error")',
            f"=IF(COUNTIFS({rngIT('C')},$A{rr})=0,0,G{rr}/COUNTIFS({rngIT('C')},$A{rr}))",
            f"=IF(G{rr}=0,0,H{rr}/G{rr})"]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=rr, column=j, value=v)
        c.font, c.border = B_FONT, BRD
        if j >= 10:
            c.number_format = "0%"
rt = r + 1 + len(NEGOCIOS)
ws.cell(row=rt, column=1, value="Total").font = BB_FONT
for j in range(2, 10):
    L = get_column_letter(j)
    c = ws.cell(row=rt, column=j, value=f"=SUM({L}{r + 1}:{L}{rt - 1})")
    c.font, c.border = BB_FONT, BRD
c = ws.cell(row=rt, column=10, value=f"=IF(COUNTA({rngIT('A')})=0,0,G{rt}/COUNTA({rngIT('A')}))")
c.number_format, c.font = "0%", BB_FONT
c = ws.cell(row=rt, column=11, value=f"=IF(G{rt}=0,0,H{rt}/G{rt})")
c.number_format, c.font = "0%", BB_FONT
r = seccion(ws, rt + 3, "3. Interfaces a probar en IT2")
INTF = [
    ("ARCA/AFIP - Factura electrónica (CAE)", "Salida", "Emitir FA, NC y ND A/B en pesos y dólares; rechazo y reintento sin duplicar número.", "E2E-02, E2E-04, E2E-07"),
    ("ARCA/AFIP - Carta de porte electrónica (CPE)", "Ida y vuelta", "Alta, confirmación, desvío y anulación de CPE; descarga en planta.", "E2E-01, E2E-08"),
    ("ARCA/AFIP - Liquidaciones de granos (WSLPG, 1116)", "Salida", "Liquidación primaria, secundaria, ajustes y certificados.", "E2E-01, E2E-02"),
    ("Interfaz de entregadores", "Entrada", "Recepción de descargas y análisis de los entregadores; rechazos.", "E2E-01, E2E-02"),
    ("ARBA - COT y padrones de IIBB", "Ida y vuelta", "Obtener COT del remito; importar padrones y recalcular alícuotas.", "E2E-04, E2E-13"),
    ("Padrones ARCA y otras jurisdicciones", "Entrada", f"Importación masiva (en ALG hay más de 900.000 modificaciones por año): tiempo y resultado.", "E2E-13"),
    ("SENASA", "Salida", "Registro de transacciones de semillas y productos fitosanitarios.", "E2E-03, E2E-12"),
    ("Bancos (Interbanking, E-Cheq, extractos)", "Ida y vuelta", "Exportar pagos, importar extractos y conciliar; E-Cheq recibidos y emitidos.", "E2E-10"),
    ("SiloHub (portal / API de consultas)", "Salida", f"Consultas de cuenta corriente, kilos y contratos; carga de ~{VOL['silohub_anio'] / 365:,.0f} consultas por día.".replace(",", "."), "IT3 rendimiento"),
    ("Balanzas de plantas", "Entrada", "Captura de pesadas bruto y tara en el ingreso a planta.", "E2E-01"),
    ("Proveedor de combustible", "Entrada", "Recepción de remitos y facturas del proveedor.", "E2E-07"),
    ("Cotizaciones BNA", "Entrada", "Cotización diaria para comprobantes y diferencia de cambio.", "E2E-10, E2E-13"),
]
tabla(ws, ["Interfaz", "Sentido", "Qué se prueba", "Ciclo E2E / prueba"], [list(x) for x in INTF], r0=r, freeze=False, filtro=False)
r += len(INTF) + 2
r = seccion(ws, r, "4. Pruebas de volumen y rendimiento en IT3 (objetivos tomados de ALG 2025)")
PERF = [
    ("Operación diaria", f"Promedio de {VOL['prom_dia_habil']:,} transacciones de negocio por día hábil (percentil 95: {VOL['p95_dia']:,}).",
     "Simular un día del percentil 95 sin degradación.", "Tiempo de respuesta de pantallas menor a 3 s en el 90% de las operaciones."),
    ("Hora pico", f"{VOL['pico_hora']:,} transacciones en una hora ({VOL['pico_hora_fecha']}); {VOL['usuarios_hora']} usuarios distintos en la misma hora.",
     "Carga concurrente de 100 usuarios en el entorno de producción.", "Sin errores ni bloqueos; tiempos dentro del objetivo."),
    ("Cierre de mes", f"Los días 27 a 31 concentran el {VOL['fin_de_mes_pct']:.0%} del volumen anual; pico de {VOL['pico_dia']:,} transacciones el {VOL['pico_dia_fecha']}.",
     "Cierre de mes completo con datos del mock 2 (asientos, diferencia de cambio, intereses, libros).", "Termina dentro de la jornada; asientos balanceados."),
    ("Integraciones de alto volumen", "SiloHub: casi 2 millones de consultas por año; padrones: más de 900.000 modificaciones por año.",
     "Carga de consultas por API e importación completa de un padrón.", "API con respuesta menor a 2 s; padrón importado en una noche."),
    ("Usuarios y sucursales", f"{VOL['usuarios_anio']} usuarios activos en {VOL['sucursales']} sucursales.", "Acceso desde las sucursales con su conectividad real.", "Tiempos aceptables en sucursales remotas."),
]
tabla(ws, ["Prueba", "Referencia ALG 2025", "Cómo se prueba", "Criterio de aceptación"],
      [[a, b.replace(",", "."), c_, d] for a, b, c_, d in PERF], r0=r, freeze=False, filtro=False)
ws.column_dimensions["A"].width = 30

# =================================================================== Casos UAT
DIA_TIPICO = [
    ("Granos", "Día de cosecha en planta: 50 ingresos con CPE, análisis, descarga y aplicación a contratos", "Kilos en planta y en cuenta de kilos cuadran con las CPE; mermas correctas."),
    ("Granos", "Fijación y liquidación de 20 contratos con retenciones y certificados", "Liquidaciones con CAE/COE, retenciones y asientos correctos."),
    ("Insumos", "Mostrador de sucursal: 30 pedidos, remitos y facturas en pesos y dólares con distintas condiciones", "Stock, cuenta corriente, percepciones y asientos correctos."),
    ("Insumos", "Recepción de compras y facturas de proveedores con diferencias de precio y cantidad", "Diferencias detectadas y autorizadas; costo actualizado."),
    ("Granos e Insumos (Logística)", "Programación de cupos y fletes de un día, con liquidación al transportista", "Flete liquidado según tarifa; CPE y remitos vinculados."),
    ("Combustible", "Día de estación de servicio: ventas, cierre de turno y caja", "Stock de surtidores, caja y cuenta corriente cuadran."),
    ("SS.AA.", "Imputación de labores e insumos a un campo y distribución de kilos entre socios", "Costo por campo y kilos por socio correctos."),
    ("Compras Generales", "Solicitud, autorización, orden de compra, recepción y factura de un servicio", "Circuito de autorización respetado; imputación a centro de costo."),
    ("Créditos y Finanzas", "Día de tesorería: cobranzas, pagos con retenciones, E-Cheq, transferencias y conciliación", "Bancos conciliados; retenciones emitidas; cuentas corrientes al día."),
    ("Créditos y Finanzas", "Revisión de crédito: bloqueo y liberación de un cliente excedido", "El sistema bloquea y libera según la política de crédito."),
    ("Contabilidad", "Cierre de mes: diferencia de cambio, intereses, asientos automáticos y balance", "Balance de sumas y saldos cuadra con los subdiarios."),
    ("Impuestos", "Liquidación mensual: libro IVA, IIBB, retenciones y percepciones, SICORE / SIRCAR", "Totales iguales a los subdiarios; archivos de presentación válidos."),
    ("RR.HH.", "Alta de empleado y asignación de rol y sucursal", "El usuario queda habilitado con el rol correcto."),
]
casos_uat = []
k = 0
for p in E2E:
    k += 1
    neg = NEG_E2E.get(p["Negocio"], p["Negocio"])
    casos_uat.append([f"UAT-{k:04d}", "E2E", p["ID Paso"], neg, p["id N1"], p["Nivel 1"], p["Acción a ejecutar"], p["Resultado esperado"],
                      ", ".join(RESP_NEG[neg].keys()) if neg in RESP_NEG else "", "UAT1"])
por_accion = defaultdict(list)
for c in CU:
    if c["Prioridad"] in ("Alta", "Media") and c["Negocio"] != "Transversal" and "-UC-" not in c["ID CU"] and "-SQL-" not in c["ID CU"]:
        por_accion[(c["id N1"], c["Acción / Funcionalidad"])].append(c)
for (idn, acc), lst in por_accion.items():
    comb = [c for c in lst if c["Clase de caso"] in ("Combinatorio", "Puntual")]
    negs = [c for c in lst if c["Clase de caso"] == "Negativo / control"]
    tope = 3 if lst[0]["Prioridad"] == "Alta" else 1
    for c in comb[:tope] + (negs[:1] if lst[0]["Prioridad"] == "Alta" else []):
        k += 1
        casos_uat.append([f"UAT-{k:04d}", "Caso de uso", c["ID CU"], c["Negocio"], str(c["id N1"]), c["Nivel 1"],
                          f'{c["Acción / Funcionalidad"]}: {c["Escenario"]}', c["Resultado esperado"], c["Responsable del Caso"], "UAT1"])
for neg, esc, res in DIA_TIPICO:
    k += 1
    casos_uat.append([f"UAT-{k:04d}", "Día típico", "-", neg, "-", "Escenario de negocio", esc, res,
                      ", ".join(RESP_NEG[neg].keys()) if neg in RESP_NEG else "", "UAT2"])
for p in E2E:
    if p["Ciclo"] == "E2E-13":
        k += 1
        casos_uat.append([f"UAT-{k:04d}", "Cierre de mes", p["ID Paso"], "Contabilidad", p["id N1"], p["Nivel 1"], p["Acción a ejecutar"],
                          p["Resultado esperado"], ", ".join(RESP_NEG["Contabilidad"].keys()), "UAT2"])
# Los casos que pidieron los usuarios clave los valida quien los pidió: todos en UAT1, al final para no correr la numeración.
for c in CU:
    if "-UC-" in c["ID CU"]:
        k += 1
        casos_uat.append([f"UAT-{k:04d}", "Pedido de usuario clave", c["ID CU"], c["Negocio"], str(c["id N1"]), c["Nivel 1"],
                          f'{c["Acción / Funcionalidad"]}: {c["Escenario"]}', c["Resultado esperado"], c["Responsable del Caso"], "UAT1"])
# Las sentencias SQL que son consultas las valida el usuario clave del proceso en UAT1 (las correcciones y parámetros quedan en IT).
for c in CU:
    if "-SQL-" in c["ID CU"] and str(c["Escenario"]).endswith("(Consulta)"):
        k += 1
        casos_uat.append([f"UAT-{k:04d}", "Sentencia SQL de ALG", c["ID CU"], c["Negocio"], str(c["id N1"]), c["Nivel 1"],
                          f'{c["Acción / Funcionalidad"]}: {c["Escenario"]}', c["Resultado esperado"], c["Responsable del Caso"], "UAT1"])
# Siembras Asociadas: las filas quedan (no se corre la numeración) pero fuera del plan por defecto.
FUERA = {c["ID CU"] for c in CU if str(c.get("Alcance") or "").startswith("Fuera")}
for row in casos_uat:
    if row[3] == "SS.AA." or row[2] in FUERA:
        row[9] = "Fuera de alcance"
ws = wb.create_sheet("Casos UAT")
titulo(ws, "Casos UAT", "UAT1: E2E y casos de prioridad Alta (3 escenarios y 1 negativo por acción) y Media (1 escenario). UAT2: día típico, cierre de mes y regresión de lo fallado.")
HU = ["ID UAT", "Origen", "ID referencia", "Negocio", "id N1", "Nivel 1", "Escenario a ejecutar", "Resultado esperado", "Usuario clave",
      "Ciclo UAT", "Ejecutó", "Estado", "Fecha", "Nº evidencia", "Nº defecto", "Conforme usuario clave"]
for row in casos_uat:
    row += ["", "Pendiente", None, "", "", ""]
N_UAT = tabla(ws, HU, casos_uat, [10, 11, 15, 16, 7, 26, 50, 50, 26, 8, 14, 11, 11, 14, 11, 11], r0=4, input_cols=(10, 11, 12, 13, 14, 15, 16))
lista(ws, 5, "J", ["UAT1", "UAT2", "Fuera de alcance"], len(casos_uat))
lista(ws, 5, "L", EST, len(casos_uat))
lista(ws, 5, "P", ["Sí", "No"], len(casos_uat))
semaforo(ws, f"L5:L{N_UAT}", verdes=["OK"], amarillos=["Bloqueado"], rojos=["Error"])
for i in range(5, N_UAT + 1):
    ws.cell(row=i, column=13).number_format = DMY
CUA = "'Casos UAT'!"
rngU = lambda col: f"{CUA}${col}$5:${col}${N_UAT}"

# =================================================================== Plan UAT
ws = wb.create_sheet("Plan UAT")
titulo(ws, "Plan de pruebas de aceptación de usuarios (UAT)", "Fechas del Plan de Trabajo; casos de la hoja Casos UAT; usuarios clave de la Base de Casos de Uso.")
r = seccion(ws, 4, "1. Ciclos")
cu_rows = [("UAT1", "Escenarios por negocio y E2E", "4.3", "Cada negocio ejecuta sus ciclos E2E y los casos de mayor uso en ALG con los datos migrados."),
           ("UAT2", "Regresión, día típico y cierre de mes", "4.5", "Re-ejecutar lo que falló en UAT1, simular un día real de cada negocio y el cierre de mes completo.")]
r0c = r
r = tabla(ws, ["Ciclo", "Nombre", "Objetivo", "# casos", "Inicio", "Fin", "Días hábiles"], [[a, b, d, None, None, None, None] for a, b, _, d in cu_rows],
          [10, 30, 62, 10, 11, 11, 10], r0=r, freeze=False, filtro=False)
for i, (cid, _, tid, _) in enumerate(cu_rows):
    rr = r0c + 1 + i
    vals = {4: f'=COUNTIFS({rngU("J")},"{cid}")', 5: f"={fecha_tarea(tid, 'I')}", 6: f"={fecha_tarea(tid, 'J')}", 7: f"=NETWORKDAYS(E{rr},F{rr})"}
    for col, v in vals.items():
        c = ws.cell(row=rr, column=col, value=v)
        c.font, c.border = B_FONT, BRD
        if col in (5, 6):
            c.number_format = DMY
r = seccion(ws, r + 2, "2. Sesiones por negocio")
r0s = r
hdr = ["Negocio", "Usuarios clave (Base de Casos de Uso)", "Procesos N1", "Casos UAT1", "Casos UAT2", "Días estimados por usuario",
       "Sesión sugerida", "Sala / modalidad", "Confirmado"]
tabla(ws, hdr, [], r0=r, freeze=False, filtro=False)
SESION = {"Granos": "Semanas 1 a 3 de UAT1", "Insumos": "Semanas 1 a 3 de UAT1", "Granos e Insumos (Logística)": "Semana 2 de UAT1",
          "Combustible": "Semana 1 de UAT1", "SS.AA.": "Semana 2 de UAT1", "Compras Generales": "Semana 1 de UAT1",
          "Créditos y Finanzas": "Semanas 2 y 3 de UAT1", "Contabilidad": "Semana 3 de UAT1 y UAT2", "Impuestos": "Semana 3 de UAT1 y UAT2",
          "RR.HH.": "Semana 1 de UAT1"}
neg_uat = [n for n in NEGOCIOS if n != "Transversal"]
for i, neg in enumerate(neg_uat):
    rr = r + 1 + i
    usuarios = ", ".join(RESP_NEG[neg].keys())
    n_users = max(1, len({u.strip() for x in RESP_NEG[neg] for u in x.split("/")}))
    nproc = sum(1 for p in PROC if p["Negocio"] == neg)
    vals = [neg, usuarios, nproc, f'=COUNTIFS({rngU("D")},$A{rr},{rngU("J")},"UAT1")', f'=COUNTIFS({rngU("D")},$A{rr},{rngU("J")},"UAT2")',
            f"=ROUNDUP((D{rr}+E{rr})/({P_PROD_UAT}*{n_users}),0)", SESION.get(neg, ""), "", "No"]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=rr, column=j, value=v)
        c.font, c.border, c.alignment = B_FONT, BRD, WRAP
        if j in (7, 8, 9):
            c.fill = INP
lista(ws, r + 1, "I", ["Sí", "No"], len(neg_uat))
ws.column_dimensions["B"].width = 50
ws.column_dimensions["H"].width = 16
ws.column_dimensions["I"].width = 11
r = r + len(neg_uat) + 1
c = ws.cell(row=r, column=1, value="Días estimados = casos / (casos por día por usuario × cantidad de usuarios clave del negocio). Los usuarios clave deben tener la agenda liberada esos días.")
c.font = N_FONT
r = seccion(ws, r + 2, "3. Reglas de la UAT")
reglas = [
    ("Quién prueba", "El usuario clave de cada caso; puede delegar en usuarios de su equipo, pero firma él."),
    ("Con qué datos", "Datos reales migrados en el mock 2 (productores, contratos, saldos). No se usan datos ficticios salvo para casos negativos."),
    ("Evidencia", "Cada caso OK lleva el número de comprobante o captura; cada Error lleva su número de defecto."),
    ("Soporte", "Un consultor del proveedor y el líder de pruebas en sala durante cada sesión; reunión diaria de 15 minutos al cierre."),
    ("Defectos", "Se registran en la hoja Defectos; los críticos y altos se corrigen dentro del ciclo y se re-testean en UAT2."),
    ("Aceptación", "Cada líder de negocio firma en la hoja Aceptación UAT cuando su negocio cumple el criterio de salida."),
]
tabla(ws, ["Tema", "Regla"], reglas, r0=r, freeze=False, filtro=False)

# =================================================================== Defectos
ws = wb.create_sheet("Defectos")
titulo(ws, "Registro de defectos (IT y UAT)", "Una fila por defecto. La fila DEF-0000 es un ejemplo del formato: se puede borrar.")
HD = ["ID", "Fecha", "Ciclo", "ID caso", "Negocio", "id N1", "Descripción", "Pasos para reproducir", "Severidad", "Estado", "Asignado a",
      "Fecha de solución", "Re-test OK", "Observaciones"]
ej = ["DEF-0000", datetime.date(2027, 6, 1), "IT1", "CU-2.10-01-010", "Granos", "2.10", "Ejemplo: el sistema permite aplicar más kilos que el saldo del contrato.",
      "1) Aplicar 35.000 kg a un contrato con saldo de 30.000 kg.", "Alta", "Cerrado", "Proveedor", datetime.date(2027, 6, 3), "Sí", ""]
NDEF = 400
rows = [ej] + [[f"DEF-{i:04d}"] + [None] * (len(HD) - 1) for i in range(1, NDEF)]
tabla(ws, HD, rows, [10, 11, 8, 16, 16, 7, 48, 40, 10, 11, 16, 11, 9, 30], r0=4, input_cols=tuple(range(2, 15)), zebra=False)
for i in range(5, 5 + NDEF):
    ws.cell(row=i, column=2).number_format = DMY
    ws.cell(row=i, column=12).number_format = DMY
lista(ws, 5, "C", ["IT1", "IT2", "IT3", "UAT1", "UAT2", "Hypercare"], NDEF)
lista(ws, 5, "E", NEGOCIOS, NDEF)
lista(ws, 5, "I", ["Crítica", "Alta", "Media", "Baja"], NDEF)
lista(ws, 5, "J", ["Nuevo", "Asignado", "Resuelto", "Re-test", "Cerrado", "Rechazado"], NDEF)
lista(ws, 5, "M", ["Sí", "No"], NDEF)
semaforo(ws, f"I5:I{4 + NDEF}", amarillos=["Media"], rojos=["Crítica", "Alta"])
DEF = "Defectos!"
rngD = lambda col: f"{DEF}${col}$5:${col}${4 + NDEF}"
ABIERTO = ["Nuevo", "Asignado", "Resuelto", "Re-test"]


def abiertos(neg_ref, sev, ciclo_pref=None):
    partes = []
    for est in ABIERTO:
        cond = f'{rngD("E")},{neg_ref},{rngD("I")},"{sev}",{rngD("J")},"{est}"'
        if ciclo_pref:
            cond += f',{rngD("C")},"{ciclo_pref}*"'
        partes.append(f"COUNTIFS({cond})")
    return "+".join(partes)


# =================================================================== Aceptación UAT
ws = wb.create_sheet("Aceptación UAT")
titulo(ws, "Aceptación UAT por negocio", "Criterio: % OK sobre el mínimo de Parámetros, 100% de E2E OK y 0 defectos críticos o altos abiertos de UAT.")
HA = ["Negocio", "Usuario clave que firma", "Casos UAT", "Ejecutados", "OK", "Error", "% OK", "Pasos E2E", "E2E OK", "Críticos abiertos",
      "Altos abiertos", "Criterio de salida", "Decisión", "Fecha", "Firma / observaciones"]
tabla(ws, HA, [], [24, 30, 9, 10, 8, 8, 8, 9, 8, 9, 9, 14, 22, 11, 30], r0=4, freeze=False, filtro=False)
for i, neg in enumerate(neg_uat):
    rr = 5 + i
    firma = RESP_NEG[neg].most_common(1)[0][0] if RESP_NEG[neg] else ""
    vals = [neg, firma, f'=COUNTIFS({rngU("D")},$A{rr})', f'=COUNTIFS({rngU("D")},$A{rr},{rngU("L")},"<>Pendiente")',
            f'=COUNTIFS({rngU("D")},$A{rr},{rngU("L")},"OK")', f'=COUNTIFS({rngU("D")},$A{rr},{rngU("L")},"Error")',
            f"=IF(C{rr}=0,0,E{rr}/C{rr})", f'=COUNTIFS({rngU("D")},$A{rr},{rngU("B")},"E2E")',
            f'=COUNTIFS({rngU("D")},$A{rr},{rngU("B")},"E2E",{rngU("L")},"OK")',
            "=" + abiertos(f"$A{rr}", "Crítica", "UAT"), "=" + abiertos(f"$A{rr}", "Alta", "UAT"),
            f'=IF(C{rr}=0,"Sin casos",IF(AND(G{rr}>={P_OK},I{rr}=H{rr},J{rr}=0,K{rr}=0),"Cumple","No cumple"))',
            "Pendiente", None, ""]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=rr, column=j, value=v)
        c.font, c.border, c.alignment = B_FONT, BRD, WRAP
        if j == 7:
            c.number_format = "0%"
        if j == 14:
            c.number_format = DMY
        if j in (2, 13, 14, 15):
            c.fill = INP
last = 4 + len(neg_uat)
lista(ws, 5, "M", ["Pendiente", "Aceptado", "Aceptado con observaciones", "Rechazado"], len(neg_uat))
semaforo(ws, f"L5:L{last}", verdes=["Cumple"], rojos=["No cumple"])
semaforo(ws, f"M5:M{last}", verdes=["Aceptado"], amarillos=["Aceptado con observaciones"], rojos=["Rechazado"])
r = last + 2
ws.cell(row=r, column=1, value="Negocios aceptados").font = BB_FONT
c = ws.cell(row=r, column=3, value=f'=COUNTIF(M5:M{last},"Aceptado*")&" de {len(neg_uat)}"')
c.font = BB_FONT
r = seccion(ws, r + 2, "Defectos abiertos de todo el proyecto por severidad")
tabla(ws, ["Severidad", "IT", "UAT", "Total abiertos"], [], r0=r, freeze=False, filtro=False)
for i, sev in enumerate(["Crítica", "Alta", "Media", "Baja"]):
    rr = r + 1 + i
    vals = [sev, "=" + abiertos('"*"', sev, "IT"), "=" + abiertos('"*"', sev, "UAT"), f"=B{rr}+C{rr}"]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=rr, column=j, value=v)
        c.font, c.border = B_FONT, BRD

# =================================================================== RACI
ws = wb.create_sheet("RACI")
titulo(ws, "Matriz RACI", "R = realiza, A = aprueba, C = consultado, I = informado.")
ROLES = ["Sponsor / Comité", "PM TH", "PM proveedor", "Líderes de negocio", "Usuarios clave", "Consultores proveedor",
         "TH Tecnología", "Equipo de datos", "Líder de pruebas", "Contabilidad / Impuestos / Auditoría"]
RACI = [
    ("Plan de proyecto y gobierno", "A", "R", "R", "C", "I", "I", "C", "I", "C", "I"),
    ("Validación de casos de uso", "I", "C", "C", "A", "R", "C", "I", "I", "R", "C"),
    ("Fit-gap y diseño", "I", "C", "R", "A", "C", "R", "C", "C", "I", "C"),
    ("Diseño de integraciones", "I", "C", "C", "C", "I", "R", "A", "I", "I", "C"),
    ("Parametrización y desarrollos", "I", "C", "A", "C", "C", "R", "C", "I", "I", "C"),
    ("Migración de datos", "I", "C", "C", "A", "R", "C", "C", "R", "I", "C"),
    ("Roles y segregación de funciones", "I", "C", "C", "C", "C", "R", "A", "I", "I", "C"),
    ("Pruebas IT", "I", "A", "C", "I", "C", "R", "R", "C", "R", "I"),
    ("Pruebas UAT", "I", "C", "C", "A", "R", "C", "C", "C", "R", "C"),
    ("Corrección de defectos", "I", "C", "A", "I", "I", "R", "R", "R", "C", "I"),
    ("Capacitación de usuarios finales", "I", "A", "C", "C", "R", "R", "I", "I", "I", "I"),
    ("Decisión Go / No-Go", "A", "R", "C", "C", "I", "I", "C", "C", "C", "C"),
    ("Cutover y migración final", "I", "A", "R", "C", "R", "R", "R", "R", "C", "C"),
    ("Soporte post-salida", "I", "A", "R", "C", "R", "R", "R", "C", "I", "C"),
    ("Primer cierre mensual e impositivo", "I", "I", "C", "C", "R", "C", "C", "I", "I", "A"),
]
r = tabla(ws, ["Actividad"] + ROLES, [list(x) for x in RACI], [34] + [13] * len(ROLES), r0=4, input_cols=tuple(range(2, len(ROLES) + 2)))
ws.row_dimensions[4].height = 45
for row in ws.iter_rows(min_row=5, max_row=r, min_col=2, max_col=len(ROLES) + 1):
    for c in row:
        c.alignment = CEN
semaforo(ws, f"B5:{get_column_letter(len(ROLES) + 1)}{r}", verdes=["A"], amarillos=["R"])

# =================================================================== Riesgos
RIES = [
    ("Disponibilidad de usuarios clave durante la cosecha gruesa (abril a junio) para fit-gap y UAT", "Alta", "Alto",
     "Planificar fit-gap y UAT fuera de abril a junio; reemplazos nombrados por negocio; agenda bloqueada.", "Sponsor"),
    ("13 procesos N1 sin evidencia en ALG (se hacen en planillas u otros sistemas)", "Alta", "Medio",
     "Confirmarlos en la tarea 1.2 y documentar cómo se hacen hoy antes del fit-gap.", "Líderes de negocio"),
    ("Export de ALG incompleto (faltan contratos, cuentas, depósitos, especies, cheques, ejercicios y otras)", "Alta", "Alto",
     "Pedir un export completo antes del diseño de migración (tarea 1.6).", "TH Tecnología"),
    ("Calidad de maestros: actualización masiva por padrones y comprobantes sin uso", "Media", "Medio",
     "En el ambiente de pruebas se importan tal cual (volumen); la depuración final se hace sobre ALG productivo (tarea 5.5) y se migran solo entidades con uso.", "Equipo de datos"),
    ("Integraciones fiscales (CAE, CPE, WSLPG, COT) con cambios normativos durante el proyecto", "Media", "Alto",
     "Seguimiento normativo mensual; homologación temprana en ARCA.", "Impuestos"),
    (f"Volumen de cierre de mes ({VOL['fin_de_mes_pct']:.0%} del año en 5 días) y API SiloHub", "Media", "Alto",
     "Pruebas de rendimiento en IT3 con objetivos de ALG; dimensionar infraestructura.", "TH Tecnología"),
    ("Usuarios de servicio y automatizaciones no documentadas (AUTOMATIZACION, SILOHUB, ALGORITMO, DESATENDIDO)", "Media", "Medio",
     "Inventariar qué hace cada uno en la fase 1 y reconstruirlo en el nuevo sistema.", "TH Tecnología"),
    ("Proliferación de comprobantes por sucursal en tesorería", "Media", "Bajo",
     "Rediseñar con un comprobante por tipo y la sucursal como atributo.", "Créditos y Finanzas"),
    ("Desvío del plan que empuje la salida a un mes de alto volumen", "Media", "Alto",
     "Holgura de la hoja Parámetros; fecha alternativa (febrero) acordada de antemano.", "PM TH"),
    ("Resistencia al cambio y curva de aprendizaje en sucursales", "Media", "Medio",
     "Usuarios clave como multiplicadores; soporte en sitio las dos primeras semanas.", "RR.HH. / PM TH"),
    ("Interfaces (por ejemplo, con Fin): no está acordado por escrito que Algoritmo exponga en ALG CORE los mismos endpoints que hoy", "Alta", "Alto",
     "Pedir el compromiso explícito de Algoritmo en el diseño de integraciones (tarea 1.5) e inventariar cada interfaz con su responsable.", "TH Tecnología"),
    ("Documentación: Algoritmo no confirmó cuándo entrega los manuales, y los genéricos no cubren la operatoria de TH", "Media", "Medio",
     "Documentación propia desde la Base de Casos de Uso y lo que generen los agentes (instructivos de trabajo, tarea A.1).", "PM TH"),
    ("Casos aprobados que no se prueban, o datos de agentes y usuarios que se pisan", "Media", "Alto",
     "Lo aprobado se prueba; control cruzado de UAT contra la auditoría (tarea 4.7); ventanas separadas para agentes y usuarios (tarea 0.6).", "Líder de pruebas"),
]
ws = wb.create_sheet("Riesgos")
titulo(ws, "Riesgos del proyecto")
rows = [[f"R-{i:02d}", d, p, im, mit, resp, "Abierto"] for i, (d, p, im, mit, resp) in enumerate(RIES, 1)]
r = tabla(ws, ["ID", "Riesgo", "Probabilidad", "Impacto", "Mitigación", "Responsable", "Estado"], rows, [7, 60, 12, 10, 60, 20, 12], r0=3,
          input_cols=(3, 4, 6, 7))
lista(ws, 4, "C", ["Alta", "Media", "Baja"], len(rows))
lista(ws, 4, "D", ["Alto", "Medio", "Bajo"], len(rows))
lista(ws, 4, "G", ["Abierto", "Mitigado", "Cerrado", "Materializado"], len(rows))
semaforo(ws, f"C4:D{r}", verdes=["Baja", "Bajo"], amarillos=["Media", "Medio"], rojos=["Alta", "Alto"])

# ----------------------------------------------------------------- orden y guardado
orden = ["Léeme", "Parámetros", "Plan de Trabajo", "Implementación", "Migración", "Cutover", "Estrategia de Pruebas",
         "Plan IT", "Casos IT", "Plan UAT", "Casos UAT", "Aceptación UAT", "Defectos", "RACI", "Riesgos"]
wb._sheets = [wb[n] for n in orden]
for w in wb.worksheets:
    w.sheet_properties.tabColor = VERDE if w.title in ("Plan de Trabajo", "Plan IT", "Plan UAT", "Implementación") else None
try:
    wb.save(OUT)
    print("ok ->", OUT)
except PermissionError:
    print("AVISO: no se pudo guardar (¿el archivo está abierto en Excel?):", OUT)
print("casos IT:", dict(cnt_it), "regresión:", cnt_regr, "| casos UAT:", Counter(r[9] for r in casos_uat), Counter(r[1] for r in casos_uat))
print("tareas:", len(TAREAS))
