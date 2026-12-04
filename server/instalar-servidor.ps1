<#
.SYNOPSIS
  Instala o actualiza el servidor ALG CORE en un Windows Server.

.DESCRIPTION
  Ejecutar desde una copia del repositorio en el servidor, en PowerShell como administrador.
  1. Verifica Node.js 20 o superior (si falta, lo instala con winget).
  2. Copia app\ y server\ a la carpeta de destino. Conserva server\.env, server\data (la base) y server\logs.
  3. Instala las dependencias de producción.
  4. Si no existe server\.env, lo crea desde .env.example con una clave de sesión nueva y
     el ingreso con Microsoft APAGADO (ENTRA_ACTIVO=0). Solo administradores y SYSTEM pueden leerlo.
  5. Opcional: crea el primer administrador con contraseña (-AdminEmail).
  6. Registra una tarea programada que levanta el servidor al iniciar Windows y lo reinicia si se cae.
  7. Opcional: sitio de IIS como proxy inverso (-SitioIIS) y regla de firewall (-AbrirFirewall).
  Se puede volver a correr para actualizar: detiene el servidor, copia lo nuevo y lo vuelve a levantar.

.EXAMPLE
  .\server\instalar-servidor.ps1 -UrlPublica https://algcore-test.tomashnos.com.ar -AdminEmail persona@tomashnos.com.ar -AdminNombre "Nombre Apellido"

.EXAMPLE
  .\server\instalar-servidor.ps1 -UrlPublica https://algcore-test.tomashnos.com.ar -SitioIIS "ALG CORE" -HostIIS algcore-test.tomashnos.com.ar
#>
[CmdletBinding()]
param(
  # Carpeta donde queda instalada la app.
  [string]$Destino = 'C:\Apps\alg-core',
  # Puerto interno de Node.
  [int]$Puerto = 3000,
  # Dirección pública (https) con la que entran los usuarios. Arma la URI de redirección de Microsoft.
  [string]$UrlPublica = '',
  # Primer administrador (entra con contraseña mientras el ingreso con Microsoft esté apagado).
  [string]$AdminEmail = '',
  [string]$AdminNombre = '',
  # Nombre de la tarea programada.
  [string]$NombreTarea = 'ALG CORE',
  # Si se indica, crea o actualiza un sitio de IIS que reenvía todo a Node (requiere URL Rewrite y ARR).
  [string]$SitioIIS = '',
  [string]$HostIIS = '',
  # Abre el puerto de Node en el firewall (solo si se entra directo, sin IIS).
  [switch]$AbrirFirewall,
  # Solo copia, instala dependencias y arma el .env: no crea tarea, sitio ni firewall (no requiere administrador).
  [switch]$SinServicio,
  # No pregunta nada (el secreto de Microsoft queda vacío para cargarlo después).
  [switch]$SinPreguntas
)

$ErrorActionPreference = 'Stop'
$Origen = Split-Path -Parent $PSScriptRoot
$ServerDir = Join-Path $Destino 'server'
function Paso([string]$t) { Write-Host "`n== $t" -ForegroundColor Green }
function Aviso([string]$t) { Write-Host "   $t" -ForegroundColor Yellow }
function Info([string]$t) { Write-Host "   $t" }
# Corre un programa externo mostrando su salida; los avisos que escribe en stderr (npm, winget) no cortan el script:
# se decide por el código de salida.
function Invoke-Nativo([string]$exe, [string[]]$argumentos) {
  $previo = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  try { & $exe @argumentos 2>&1 | ForEach-Object { Write-Host "   $_" } } finally { $ErrorActionPreference = $previo }
  return $LASTEXITCODE
}

$identidad = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
$esAdmin = $identidad.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $SinServicio -and -not $esAdmin) {
  throw 'Abrí PowerShell como administrador (o usá -SinServicio para solo copiar e instalar dependencias).'
}
if ($UrlPublica) {
  $u = $null
  if (-not [Uri]::TryCreate($UrlPublica, [UriKind]::Absolute, [ref]$u)) { throw "La dirección pública '$UrlPublica' no es válida." }
  if ($u.Scheme -ne 'https' -and $u.Host -ne 'localhost') { throw 'La dirección pública tiene que ser https (Microsoft no acepta http salvo en localhost).' }
  $UrlPublica = $UrlPublica.TrimEnd('/')
}
if (-not (Test-Path (Join-Path $Origen 'app\index.html')) -or -not (Test-Path (Join-Path $Origen 'server\server.js'))) {
  throw "No encuentro app\ y server\ en $Origen. Corré el script desde la copia del repositorio."
}

# ── 1. Node.js ─────────────────────────────────────────────────────────────────
Paso 'Node.js'
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw 'Falta Node.js 20 o superior y este servidor no tiene winget. Instalalo desde https://nodejs.org y volvé a correr el script.'
  }
  Info 'No está instalado: lo instalo con winget (Node.js LTS).'
  [void](Invoke-Nativo 'winget' @('install', '--id', 'OpenJS.NodeJS.LTS', '--source', 'winget', '--silent', '--accept-package-agreements', '--disable-interactivity'))
  $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
  $node = Get-Command node -ErrorAction SilentlyContinue
  if (-not $node) { throw 'No se pudo instalar Node.js con winget. Instalalo a mano desde https://nodejs.org.' }
}
$nodeExe = $node.Source
$version = (& $nodeExe --version).Trim()
if ([int]($version.TrimStart('v').Split('.')[0]) -lt 20) { throw "Hace falta Node.js 20 o superior; este servidor tiene $version." }
$npm = Join-Path (Split-Path $nodeExe) 'npm.cmd'
Info "Node $version en $nodeExe"

# ── 2. Detener el servidor si ya estaba instalado ─────────────────────────────
if (-not $SinServicio) {
  $tarea = Get-ScheduledTask -TaskName $NombreTarea -ErrorAction SilentlyContinue
  if ($tarea) {
    Paso 'Deteniendo la versión instalada'
    Stop-ScheduledTask -TaskName $NombreTarea -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
  }
}

# ── 3. Copia de archivos ──────────────────────────────────────────────────────
Paso "Copiando la app a $Destino"
New-Item -ItemType Directory -Force -Path $Destino | Out-Null
foreach ($d in @('app', 'server')) {
  # /MIR deja el destino igual al origen, salvo lo excluido: la base, los logs, las dependencias y el .env no se tocan.
  robocopy (Join-Path $Origen $d) (Join-Path $Destino $d) /MIR /XD node_modules data logs /XF .env /R:2 /W:2 /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "Falló la copia de $d (robocopy devolvió $LASTEXITCODE)." }
}
$global:LASTEXITCODE = 0
Info 'Archivos copiados.'

# ── 4. Dependencias ───────────────────────────────────────────────────────────
Paso 'Instalando dependencias (requiere salida a internet hacia registry.npmjs.org)'
Push-Location $ServerDir
try {
  if ((Invoke-Nativo $npm @('ci', '--omit=dev', '--no-fund', '--no-audit')) -ne 0) { throw 'npm ci falló. Revisá la salida de arriba (proxy, permisos o conexión).' }
  if ((Invoke-Nativo $nodeExe @('-e', "const D=require('better-sqlite3'); new D(':memory:').close(); console.log('Base SQLite lista.')")) -ne 0) { throw 'better-sqlite3 no cargó. Puede faltar su binario: corré "npm rebuild better-sqlite3" en ' + $ServerDir }
} finally { Pop-Location }

# ── 5. Configuración (.env) ───────────────────────────────────────────────────
Paso 'Configuración'
$envPath = Join-Path $ServerDir '.env'
$utf8 = New-Object System.Text.UTF8Encoding($false)
function Set-Clave([string[]]$lineas, [string]$clave, [string]$valor) {
  $hecho = $false
  $salida = foreach ($l in $lineas) {
    if ($l -match "^\s*#?\s*$clave=") { $hecho = $true; "$clave=$valor" } else { $l }
  }
  if (-not $hecho) { $salida = @($salida) + "$clave=$valor" }
  return , @($salida)
}
if (-not (Test-Path $envPath)) {
  $lineas = [IO.File]::ReadAllLines((Join-Path $ServerDir '.env.example'), $utf8)
  $bytes = New-Object byte[] 48
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $jwt = -join ($bytes | ForEach-Object { '{0:x2}' -f $_ })
  $base = $UrlPublica
  if (-not $base) { $base = "http://localhost:$Puerto" }
  $lineas = Set-Clave $lineas 'PORT' "$Puerto"
  $lineas = Set-Clave $lineas 'NODE_ENV' 'production'
  $lineas = Set-Clave $lineas 'JWT_SECRET' $jwt
  $lineas = Set-Clave $lineas 'APP_BASE_URL' $base
  $lineas = Set-Clave $lineas 'ENTRA_ACTIVO' '0'
  $lineas = Set-Clave $lineas 'LOG_FILE' 'logs/servidor.log'
  if (-not $SinPreguntas) {
    $sec = Read-Host -AsSecureString 'Secreto de cliente de Microsoft (Enter para cargarlo después)'
    $plano = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    if ($plano) { $lineas = Set-Clave $lineas 'ENTRA_CLIENT_SECRET' $plano }
    $plano = $null
  }
  [IO.File]::WriteAllLines($envPath, $lineas, $utf8)
  Info "Creado $envPath con una clave de sesión nueva. Ingreso con Microsoft: apagado (ENTRA_ACTIVO=0)."
} else {
  $lineas = [IO.File]::ReadAllLines($envPath, $utf8)
  if ($UrlPublica) { $lineas = Set-Clave $lineas 'APP_BASE_URL' $UrlPublica; Info "APP_BASE_URL actualizada a $UrlPublica." }
  if (-not ($lineas -match '^\s*LOG_FILE=')) { $lineas = Set-Clave $lineas 'LOG_FILE' 'logs/servidor.log' }
  if (-not ($lineas -match "^\s*PORT=$Puerto\s*$")) { $lineas = Set-Clave $lineas 'PORT' "$Puerto" }
  [IO.File]::WriteAllLines($envPath, $lineas, $utf8)
  Info "Se conserva el .env existente."
}
if ($esAdmin) {
  # El .env tiene el secreto de Microsoft y la clave de sesión: solo administradores y SYSTEM.
  if ((Invoke-Nativo 'icacls' @($envPath, '/inheritance:r', '/grant:r', '*S-1-5-32-544:F', '*S-1-5-18:F')) -ne 0) { throw 'No se pudieron restringir los permisos del .env.' }
  Info '.env protegido: solo lo leen administradores y SYSTEM.'
} else {
  Aviso 'Sin permisos de administrador no se restringió el acceso al .env.'
}

# ── 6. Primer administrador ───────────────────────────────────────────────────
if ($AdminEmail) {
  Paso "Administrador $AdminEmail"
  if (-not $AdminNombre) { $AdminNombre = $AdminEmail }
  $sec = Read-Host -AsSecureString 'Contraseña (10 caracteres o más)'
  $env:ALG_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
  Push-Location $ServerDir
  try {
    if ((Invoke-Nativo $nodeExe @('scripts/crearUsuario.js', $AdminEmail, $AdminNombre, 'admin')) -ne 0) { throw 'No se pudo crear el administrador.' }
  } finally { Pop-Location; Remove-Item Env:ALG_PASSWORD -ErrorAction SilentlyContinue }
}

if ($SinServicio) {
  Paso 'Listo (sin servicio)'
  Info "Para probarlo: cd `"$ServerDir`"; node server.js"
  return
}

# ── 7. Tarea programada (arranca con Windows, se reinicia si se cae) ──────────
Paso "Tarea programada '$NombreTarea'"
$accion = New-ScheduledTaskAction -Execute $nodeExe -Argument 'server.js' -WorkingDirectory $ServerDir
$disparador = New-ScheduledTaskTrigger -AtStartup
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
$cuenta = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
if (Get-ScheduledTask -TaskName $NombreTarea -ErrorAction SilentlyContinue) { Unregister-ScheduledTask -TaskName $NombreTarea -Confirm:$false }
Register-ScheduledTask -TaskName $NombreTarea -Action $accion -Trigger $disparador -Settings $ajustes -Principal $cuenta `
  -Description 'Servidor de la app ALG CORE (Tomás Hnos.)' | Out-Null
Start-ScheduledTask -TaskName $NombreTarea

$salud = $null
for ($i = 0; $i -lt 20 -and -not $salud; $i++) {
  Start-Sleep -Seconds 1
  try { $salud = Invoke-RestMethod -Uri "http://localhost:$Puerto/api/salud" -TimeoutSec 3 } catch { $salud = $null }
}
if (-not $salud) { throw "El servidor no respondió en http://localhost:$Puerto. Revisá $ServerDir\logs\servidor.log" }
Info "Servidor respondiendo en http://localhost:$Puerto (ingreso con Microsoft: $(if ($salud.sso) { 'habilitado' } else { 'apagado' }))."

# ── 8. IIS como proxy inverso (opcional) ──────────────────────────────────────
if ($SitioIIS) {
  Paso "Sitio de IIS '$SitioIIS'"
  if (-not (Test-Path "$env:windir\System32\inetsrv\rewrite.dll")) { throw 'Falta el módulo URL Rewrite de IIS. Instalalo y volvé a correr el script.' }
  if (-not (Test-Path "$env:ProgramFiles\IIS\Application Request Routing")) { throw 'Falta Application Request Routing (ARR) de IIS. Instalalo y volvé a correr el script.' }
  Import-Module WebAdministration
  & "$env:windir\System32\inetsrv\appcmd.exe" set config -section:system.webServer/proxy /enabled:"True" /preserveHostHeader:"True" /commit:apphost | Out-Null
  $iisDir = Join-Path $Destino 'iis'
  New-Item -ItemType Directory -Force -Path $iisDir | Out-Null
  $webConfig = @"
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
        <rule name="ALG CORE a Node" stopProcessing="true">
          <match url="(.*)" />
          <serverVariables>
            <set name="HTTP_X_FORWARDED_PROTO" value="https" />
          </serverVariables>
          <action type="Rewrite" url="http://localhost:$Puerto/{R:1}" />
        </rule>
      </rules>
    </rewrite>
    <security><requestFiltering><requestLimits maxAllowedContentLength="1048576" /></requestFiltering></security>
  </system.webServer>
</configuration>
"@
  [IO.File]::WriteAllText((Join-Path $iisDir 'web.config'), $webConfig, $utf8)
  # Permite que el sitio fije X-Forwarded-Proto.
  & "$env:windir\System32\inetsrv\appcmd.exe" set config -section:system.webServer/rewrite/allowedServerVariables /+"[name='HTTP_X_FORWARDED_PROTO']" /commit:apphost 2>$null | Out-Null
  if (-not (Get-Website -Name $SitioIIS -ErrorAction SilentlyContinue)) {
    if ($HostIIS) { New-Website -Name $SitioIIS -PhysicalPath $iisDir -HostHeader $HostIIS -Port 80 | Out-Null }
    else { New-Website -Name $SitioIIS -PhysicalPath $iisDir -Port 80 | Out-Null }
    Info "Sitio creado con enlace http en el puerto 80$(if ($HostIIS) { " para $HostIIS" })."
  } else {
    Set-ItemProperty "IIS:\Sites\$SitioIIS" -Name physicalPath -Value $iisDir
    Info 'Sitio existente actualizado.'
  }
  Aviso 'Agregá el enlace https con el certificado del dominio en el Administrador de IIS (Sitios → Enlaces).'
}

# ── 9. Firewall (opcional) ────────────────────────────────────────────────────
if ($AbrirFirewall) {
  Paso "Firewall: puerto $Puerto"
  $nombreRegla = "ALG CORE $Puerto"
  if (-not (Get-NetFirewallRule -DisplayName $nombreRegla -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName $nombreRegla -Direction Inbound -Protocol TCP -LocalPort $Puerto -Action Allow | Out-Null
  }
  Info 'Regla creada.'
}

# ── Resumen ───────────────────────────────────────────────────────────────────
$baseFinal = (([IO.File]::ReadAllLines($envPath, $utf8) | Where-Object { $_ -match '^\s*APP_BASE_URL=' }) -replace '^\s*APP_BASE_URL=', '' | Select-Object -First 1)
Paso 'Listo'
Info "App:            $baseFinal"
Info "Instalada en:   $Destino"
Info "Log:            $ServerDir\logs\servidor.log"
Info "Base de datos:  $ServerDir\data\alg-core.db (hacé copia de seguridad de esta carpeta)"
Write-Host ''
Aviso 'Para habilitar el ingreso con Microsoft:'
Aviso "  1. En Entra (registro de la app → Autenticación → plataforma Web) registrá: $baseFinal/api/auth/entra/callback"
Aviso '  2. Entrá como administrador → Administrar → Microsoft (SSO) → marcá "Ingreso con Microsoft habilitado" → Guardar.'
