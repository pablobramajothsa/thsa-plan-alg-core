# ALG CORE - Casos de uso, scripts de prueba y plan del nuevo ERP

Material de Tomás Hnos. para reemplazar el núcleo de ALG por un nuevo ERP. Uso interno.

## Contenido

| Ruta | Qué es |
|---|---|
| `ALG CORE - Catálogo de Casos de Uso V2.xlsx` | Catálogo original (hoja CalendarioFINAL), punto de partida. |
| `ALG CORE - Base de Casos de Uso v1.xlsx` | 1.051 casos de uso sobre 103 procesos N1, priorizados con el uso real de ALG en 2025. |
| `ALG CORE - Script de Prueba v0.xlsx` | 708 pruebas verticales, 13 ciclos E2E (80 pasos) y 90 datos de prueba. |
| `ALG CORE - Plan de Implementación y Pruebas v0.xlsx` | Plan de trabajo (Gantt), implementación, migración, cutover, planes IT y UAT, defectos, RACI y riesgos. |
| `app/` | App web con los casos de uso, los scripts de prueba y el plan (estructura front-end TH). |
| `server/` | Servidor de la app con ingreso por Microsoft (estándar SSO THSA), roles y base propia. Ver `server/README.md`. |
| `scripts/` | Programas que generan todo lo anterior. Ver `scripts/README.md`. |

## App

`app/index.html` muestra los datos de `app/data/*.json`. Publicada como artefacto de Claude, guarda en una base compartida
la validación de casos, la ejecución de pruebas IT, E2E y UAT, los defectos y el estado de tareas, migración, cutover y riesgos.
Abierta desde un servidor web común (por ejemplo `python -m http.server --directory app`) funciona en modo consulta.

Servida por `server/` pide ingreso con la cuenta de Microsoft de la empresa (o usuario y contraseña) y guarda los registros
en la base del servidor. Sistemas entra como administrador: cambia fechas, duraciones, predecesoras y responsables del plan,
los estados del plan, los usuarios y la configuración de Microsoft. El resto de la organización entra como usuario.

## Regenerar

Ver `scripts/README.md`. El export de ALG (`Tablas_DB/`) no se versiona por su tamaño.
