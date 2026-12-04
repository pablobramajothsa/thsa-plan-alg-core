# Generación de la Base de Casos de Uso y del Script de Prueba v0

Requisitos: Python 3.10+ y `pip install -r requirements.txt`.

Ejecutar desde la carpeta del proyecto, en este orden:

1. `python scripts/01_resumir_auditoria.py Tablas_DB datos`
   Resume `transacciones_auditoria` (~4 GB) en `datos/auditoria_resumen.csv`.
   Tarda varios minutos. Solo hay que volver a correrlo si llega un export nuevo.
2. `python scripts/02_generar_base_cu.py .`
   Lee `CalendarioFINAL`, el resumen de auditoría, `casuistica.py` y los maestros de `Tablas_DB`.
   Genera `ALG CORE - Base de Casos de Uso v1.xlsx` y `ALG CORE - Script de Prueba v0.xlsx`.

3. `python scripts/03_generar_planes.py .`
   Genera `ALG CORE - Plan de Implementación y Pruebas v0.xlsx`, con el plan de trabajo, la implementación,
   la migración, el cutover y los planes de pruebas IT y UAT. Toma los casos de las dos planillas anteriores.
   Las tareas, la migración, el cutover y los riesgos se editan en las listas de este script.

4. `python scripts/04_exportar_app.py .`
   Exporta los datos de las tres planillas a `app/data/*.json` para la app web (corre también el paso 3).

Para agregar o corregir casos, editá `scripts/casuistica.py` (acciones por proceso N1, variables,
casos negativos, ciclos E2E y datos de prueba) y volvé a correr el paso 2.

Nota: al regenerar, se pisan las columnas de validación y ejecución de las planillas.
Antes de regenerar, guardá una copia de las planillas que ya estén en uso.
