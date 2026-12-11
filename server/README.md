# Servidor ALG CORE

Sirve la app de `../app`, exige sesión para ver los datos y guarda validaciones, pruebas, defectos, estados y
parámetros del plan en SQLite (`server/data/alg-core.db`). El ingreso sigue el **Estándar SSO Microsoft THSA**:
OIDC con código de autorización + PKCE, cliente confidencial, el secreto queda solo en el servidor y la sesión es
un JWT propio de 24 horas. El ingreso con usuario y contraseña convive con Microsoft.

## Requisitos

- Node.js 20 o superior.
- Un registro de aplicación en Microsoft Entra ID (inquilino de Tomás Hnos., "Solo mi organización").

## Puesta en marcha

```powershell
cd server
copy .env.example .env      # completar JWT_SECRET y ENTRA_CLIENT_SECRET
npm install
npm start                   # http://localhost:3000
```

`JWT_SECRET`: una cadena larga al azar (por ejemplo `node -e "console.log(require('crypto').randomBytes(48).toString('hex'))"`).
Con `NODE_ENV=production` el servidor no arranca sin ella.

Primer administrador sin Microsoft (opcional):

```powershell
npm run crear-usuario -- persona@tomashnos.com.ar "Nombre Apellido" admin "contraseña-de-10-o-más"
```

## Registro en Entra ID

1. **Autenticación → Agregar plataforma → Web**, URI de redirección: `{APP_BASE_URL}/api/auth/entra/callback`
   (por ejemplo `http://localhost:3000/api/auth/entra/callback` y la de producción en https).
2. **Permisos de API (Microsoft Graph, delegados)**: `openid`, `profile`, `email`, `User.Read`.
   `User.Read` se usa para leer el departamento y asignar el rol.
3. Para buscar personas en Administrar → Usuarios: permiso de **aplicación** `User.ReadBasic.All` con consentimiento
   del administrador. Sin él, todo funciona salvo esa búsqueda.
4. **Certificados y secretos**: el valor va en `ENTRA_CLIENT_SECRET` (o en Administrar → Microsoft (SSO)).

## Roles

| Rol | Quién | Qué puede hacer |
|---|---|---|
| Administrador | Departamento de Microsoft listado en `admin_departamentos` (por defecto **Sistemas**) o correo en `ADMIN_EMAILS` | Todo lo de usuario, más: fechas, duraciones, predecesoras y responsables del plan; estados de tareas, Go/No-Go, migración, cutover y riesgos; usuarios; configuración de Microsoft. |
| Usuario | El resto de la organización | Consultar todo; validar casos; registrar pruebas IT, E2E y UAT; registrar defectos. |

- Con `alta_automatica` en 1, cualquier persona de la organización que entra con Microsoft queda dada de alta.
- El rol automático se recalcula en cada ingreso según el departamento vigente en Microsoft.
  Un administrador puede fijarlo a mano en Administrar → Usuarios; un rol fijo no cambia con el departamento.
- Un administrador no puede quitarse el rol ni desactivarse a sí mismo.

## Configuración

Lo que un administrador guarda en **Administrar → Microsoft (SSO)** tiene prioridad sobre el `.env`:

| Pantalla | Variable de entorno | Uso |
|---|---|---|
| Ingreso con Microsoft habilitado | `ENTRA_ACTIVO` | 1 o 0. Con 0 se entra solo con contraseña. Habilitarlo cuando la URI de redirección esté registrada |
| Id. de directorio (inquilino) | `ENTRA_TENANT_ID` | Inquilino de Entra ID |
| Id. de aplicación (cliente) | `ENTRA_CLIENT_ID` | Registro de la aplicación |
| Secreto de cliente | `ENTRA_CLIENT_SECRET` | Nunca se muestra completo ni llega al navegador |
| Vencimiento del secreto | `ENTRA_SECRET_VENCE` | Aviso 60 días antes |
| Dirección pública de la app | `APP_BASE_URL` | Arma la URI de redirección; https salvo localhost |
| Departamentos administradores | `ADMIN_DEPARTAMENTOS` | Separados por coma; sin tildes ni mayúsculas en la comparación |
| Alta automática | `ALTA_AUTOMATICA` | 1 o 0 |

Otras variables: `PORT` (3000), `NODE_ENV`, `JWT_SECRET`, `ADMIN_EMAILS`, `DATA_DIR` (carpeta de la base), `APP_DIR`.

## API

| Ruta | Acceso | Qué hace |
|---|---|---|
| `POST /api/auth/login` | público | Ingreso con correo y contraseña (10 intentos fallidos cada 15 min por IP) |
| `GET /api/auth/yo` | sesión | Usuario actual |
| `GET /api/auth/entra/estado`, `/inicio`, `/callback`, `/cliente` | público | Flujo de Microsoft (estándar SSO THSA) |
| `GET /api/registros` · `PUT /api/registros/:col/:k` | sesión (`est` solo admin; `cun` solo quien lo cargó o admin) | Validaciones, pruebas, defectos, estados y casos de uso agregados a mano (`cun`, ID `CU-<proceso>-M01`; con `_nuevo` toma la siguiente clave libre) |
| `GET /api/plan-config` · `PUT` | sesión · admin | Ajustes del plan sobre la planilla |
| `GET/POST /api/usuarios` · `PUT /api/usuarios/:id` | admin | Usuarios |
| `GET/PUT /api/admin/entra-config` · `POST …/probar` | admin | Configuración de Microsoft |
| `GET /api/admin/entra/directorio?buscar=` | admin | Búsqueda en el directorio |
| `/data/*.json` | sesión | Casos, pruebas y plan exportados |

Todo cambio queda en la tabla `auditoria` con fecha, usuario y detalle.

## Instalación en Windows Server (script)

Alcanza con copiar **solo** `server\instalar-servidor.ps1` al servidor: si no está dentro de una copia del repositorio, descarga la última versión de GitHub (rama `main`) y sigue. Si el repositorio es privado, pide un token de GitHub de solo lectura (fine-grained, permiso *Contents: Read-only* sobre este repositorio), que no se guarda. Abrir PowerShell **como administrador** en la carpeta del script:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\instalar-servidor.ps1 -UrlPublica https://algcore-test.tomashnos.com.ar -AdminEmail persona@tomashnos.com.ar -AdminNombre "Nombre Apellido"
```

El script verifica Node.js 20+ (lo instala con winget si falta), copia `app\` y `server\` a `C:\Apps\alg-core`,
instala dependencias, crea `server\.env` con una clave de sesión nueva y el **ingreso con Microsoft apagado**
(pide el secreto de Microsoft; Enter para cargarlo después), deja el `.env` legible solo por administradores y SYSTEM,
crea el primer administrador (pide la contraseña) y registra la tarea programada **ALG CORE**, que levanta el servidor
al iniciar Windows y lo reinicia si se cae. El log queda en `server\logs\servidor.log`.

| Parámetro | Para qué |
|---|---|
| `-Destino` | Carpeta de instalación (por defecto `C:\Apps\alg-core`) |
| `-Puerto` | Puerto interno de Node (3000) |
| `-UrlPublica` | Dirección https de la app; arma la URI de redirección |
| `-AdminEmail`, `-AdminNombre` | Primer administrador con contraseña |
| `-SitioIIS`, `-HostIIS` | Sitio de IIS que reenvía a Node. Con `-UrlPublica` https se arma solo: sitio "ALG CORE" para ese nombre, enlace https (SNI) con el certificado vigente del equipo para el nombre o su comodín, y redirección http → https. Requiere URL Rewrite y ARR |
| `-CertThumbprint` | Elegir el certificado a mano en lugar de buscarlo |
| `-AbrirFirewall` | Abre el puerto de Node (solo si se entra directo, sin IIS) |
| `-SinServicio` | Solo copia, dependencias y `.env` (no requiere administrador) |
| `-SinPreguntas` | No pregunta el secreto (se carga después) |
| `-Repositorio`, `-Rama` | De dónde se descarga (por defecto `pablobramajothsa/thsa-plan-alg-core`, `main`) |
| `-ZipUrl` | Descargar el zip de otra dirección (espejo interno) |

Para **actualizar**, se vuelve a correr el mismo comando (descarga la última versión): detiene la tarea, copia,
reinstala dependencias y la levanta de nuevo. No toca `.env`, `data\` (la base) ni `logs\`.

Para **habilitar Microsoft** después: registrar `{UrlPublica}/api/auth/entra/callback` en Entra (plataforma Web) y en la
app, Administrar → Microsoft (SSO) → "Ingreso con Microsoft habilitado".

## Publicación

**IIS (Windows Server)**: instalar Node 20, URL Rewrite y ARR; correr `npm start` como servicio (por ejemplo con
NSSM) y publicar un sitio https con proxy inverso a `http://localhost:3000`. `APP_BASE_URL` = la dirección https pública.

**Railway u otro PaaS**: raíz del repositorio con comando `cd server && npm install && npm start`, variables del `.env`
cargadas como variables del servicio y un volumen montado en `DATA_DIR` para que la base no se pierda en cada despliegue.

En ambos casos, agregar la URI de redirección de producción en Entra ID.
