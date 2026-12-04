<#
.SYNOPSIS
  Instala o actualiza el servidor ALG CORE en un Windows Server.

.DESCRIPTION
  Ejecutar en PowerShell como administrador. Alcanza con tener solo este archivo: si no está dentro de una
  copia del repositorio, descarga la última versión de GitHub y sigue con la instalación.
  0. Descarga el repositorio (zip de GitHub; si es privado, pide un token de solo lectura).
  1. Verifica Node.js 20 o superior (si falta, lo instala con winget o con el instalador oficial de nodejs.org).
  2. Copia app\ y server\ a la carpeta de destino. Conserva server\.env, server\data (la base) y server\logs.
  3. Instala las dependencias de producción.
  4. Si no existe server\.env, lo crea desde .env.example con una clave de sesión nueva y
     el ingreso con Microsoft APAGADO (ENTRA_ACTIVO=0). Solo administradores y SYSTEM pueden leerlo.
  5. Opcional: crea el primer administrador con contraseña (-AdminEmail).
  6. Registra una tarea programada que levanta el servidor al iniciar Windows y lo reinicia si se cae.
  7. Con -UrlPublica https: sitio de IIS para ese nombre que reenvía a Node, enlace https con el certificado
     del servidor que corresponda (por ejemplo *.tomashnos.com.ar) y redirección de http a https.
     Requiere los módulos URL Rewrite y Application Request Routing (ARR) de IIS.
  8. Opcional: regla de firewall para entrar directo a Node (-AbrirFirewall).
  Se puede volver a correr para actualizar: detiene el servidor, copia lo nuevo y lo vuelve a levantar.

.EXAMPLE
  .\instalar-servidor.ps1 -UrlPublica https://algcore-test.tomashnos.com.ar -AdminEmail persona@tomashnos.com.ar -AdminNombre "Nombre Apellido"

.EXAMPLE
  .\instalar-servidor.ps1 -UrlPublica https://testpac.tomashnos.com.ar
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
  # Sitio de IIS que reenvía todo a Node. Con -UrlPublica https se arma solo ('ALG CORE', nombre de la dirección).
  [string]$SitioIIS = '',
  [string]$HostIIS = '',
  # Huella del certificado para el enlace https. Si no se indica, se busca en el almacén del equipo uno vigente
  # para el nombre (o comodín, por ejemplo *.tomashnos.com.ar) y se usa el que vence más tarde.
  [string]$CertThumbprint = '',
  # Abre el puerto de Node en el firewall (solo si se entra directo, sin IIS).
  [switch]$AbrirFirewall,
  # Solo copia, instala dependencias y arma el .env: no crea tarea, sitio ni firewall (no requiere administrador).
  [switch]$SinServicio,
  # No pregunta nada (el secreto de Microsoft queda vacío para cargarlo después).
  [switch]$SinPreguntas,
  # Repositorio de GitHub (dueño/nombre) y rama de donde se descarga la app.
  [string]$Repositorio = 'pablobramajothsa/thsa-plan-alg-core',
  [string]$Rama = 'main',
  # Token de GitHub de solo lectura (Contents: Read) si el repositorio es privado. Mejor no pasarlo acá:
  # si hace falta, el script lo pide sin mostrarlo, o lo toma de la variable de entorno GITHUB_TOKEN.
  [string]$GitHubToken = '',
  # Descargar el zip desde otra dirección (espejo interno o pruebas) en lugar de GitHub.
  [string]$ZipUrl = ''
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
  # Dirección https real: se publica por IIS con ese nombre.
  if ($u.Scheme -eq 'https' -and $u.Host -ne 'localhost') {
    if (-not $HostIIS) { $HostIIS = $u.Host }
    if (-not $SitioIIS -and -not $SinServicio) { $SitioIIS = 'ALG CORE' }
  }
}

# ── 0. Código de la app: si este archivo está suelto, se descarga el repositorio ───
$hayCopia = (Test-Path (Join-Path $Origen 'app\index.html')) -and (Test-Path (Join-Path $Origen 'server\server.js'))
if (-not $hayCopia) {
  Paso "Descargando ALG CORE ($Repositorio, rama $Rama)"
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
  $ProgressPreference = 'SilentlyContinue'
  $temporal = Join-Path $env:TEMP ('alg-core-' + (Get-Date -Format 'yyyyMMddHHmmss'))
  New-Item -ItemType Directory -Force -Path $temporal | Out-Null
  $zip = Join-Path $temporal 'repositorio.zip'
  $token = $GitHubToken
  if (-not $token) { $token = $env:GITHUB_TOKEN }
  $url = $ZipUrl
  if (-not $url) { $url = "https://api.github.com/repos/$Repositorio/zipball/$Rama" }
  $intento = 0
  while ($true) {
    $intento++
    $cab = @{ 'User-Agent' = 'instalador-alg-core'; 'Accept' = 'application/vnd.github+json' }
    if ($token -and -not $ZipUrl) { $cab['Authorization'] = "Bearer $token" }
    try { Invoke-WebRequest -Uri $url -Headers $cab -OutFile $zip -UseBasicParsing; break }
    catch {
      $codigo = 0
      if ($_.Exception.Response) { $codigo = [int]$_.Exception.Response.StatusCode }
      # GitHub responde 404 (no 403) a un repositorio privado sin token.
      if (($codigo -eq 404 -or $codigo -eq 401 -or $codigo -eq 403) -and -not $ZipUrl -and $intento -le 2) {
        if ($SinPreguntas) { throw "GitHub no entrega $Repositorio ($codigo). Si es privado, pasá un token de solo lectura en la variable GITHUB_TOKEN." }
        if ($token) { Aviso "GitHub rechazó el token ($codigo). Revisá que tenga acceso de lectura a $Repositorio." }
        else { Aviso "El repositorio es privado o no existe ($codigo)." }
        Info 'Pegá un token de GitHub de solo lectura (Settings → Developer settings → Fine-grained tokens,'
        Info "repositorio $Repositorio, permiso Contents: Read-only). No se guarda en ningún lado."
        $sec = Read-Host -AsSecureString 'Token de GitHub'
        $token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
        if (-not $token) { throw 'Sin token no se puede descargar un repositorio privado.' }
        continue
      }
      throw "No se pudo descargar $url ($($_.Exception.Message)). Revisá la salida a internet o el proxy del servidor."
    }
  }
  $token = $null
  Expand-Archive -Path $zip -DestinationPath $temporal -Force
  $raiz = Get-ChildItem $temporal -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'server\instalar-servidor.ps1') } | Select-Object -First 1
  if (-not $raiz) { throw 'El zip descargado no tiene server\instalar-servidor.ps1: ¿es el repositorio correcto?' }
  Info "Descargado en $($raiz.FullName)"
  # Sigue con el instalador de la versión descargada (puede ser más nuevo que este archivo).
  $parametros = @{}
  foreach ($k in $PSBoundParameters.Keys) { if ($k -notin @('GitHubToken', 'ZipUrl')) { $parametros[$k] = $PSBoundParameters[$k] } }
  try { & (Join-Path $raiz.FullName 'server\instalar-servidor.ps1') @parametros }
  finally { Remove-Item -Recurse -Force $temporal -ErrorAction SilentlyContinue }
  return
}

# ── 1. Node.js ─────────────────────────────────────────────────────────────────
Paso 'Node.js'
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    Info 'No está instalado: lo instalo con winget (Node.js LTS).'
    [void](Invoke-Nativo 'winget' @('install', '--id', 'OpenJS.NodeJS.LTS', '--source', 'winget', '--silent', '--accept-package-agreements', '--disable-interactivity'))
  } else {
    # Windows Server no trae winget: instalador oficial de nodejs.org, verificado con su SHA-256 publicado.
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = 'SilentlyContinue'
    $lts = (Invoke-RestMethod -Uri 'https://nodejs.org/dist/index.json' -UseBasicParsing) | Where-Object { $_.lts } | Select-Object -First 1
    $msiNombre = "node-$($lts.version)-x64.msi"
    $msi = Join-Path $env:TEMP $msiNombre
    Info "No está instalado: descargo Node.js $($lts.version) LTS de nodejs.org."
    Invoke-WebRequest -Uri "https://nodejs.org/dist/$($lts.version)/$msiNombre" -OutFile $msi -UseBasicParsing
    $sumas = (Invoke-WebRequest -Uri "https://nodejs.org/dist/$($lts.version)/SHASUMS256.txt" -UseBasicParsing).Content
    $esperado = (($sumas -split "`n") | Where-Object { $_ -match [regex]::Escape($msiNombre) + '$' } | Select-Object -First 1) -replace '\s.*$', ''
    if (-not $esperado -or (Get-FileHash $msi -Algorithm SHA256).Hash -ne $esperado.ToUpper()) { Remove-Item $msi -Force; throw 'El instalador de Node.js no coincide con el SHA-256 publicado; no se instala.' }
    $p = Start-Process msiexec.exe -ArgumentList @('/i', "`"$msi`"", '/qn', '/norestart') -Wait -PassThru
    Remove-Item $msi -Force -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0 -and $p.ExitCode -ne 3010) { throw "La instalación de Node.js terminó con código $($p.ExitCode)." }
  }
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
# /MIR deja el destino igual al origen. En server\ se excluyen la base (data), los logs, las dependencias y el .env,
# que no se tocan. app\ se copia entera: su carpeta data\ son los casos, pruebas y plan exportados.
$comunes = @('/MIR', '/R:2', '/W:2', '/NFL', '/NDL', '/NJH', '/NJS', '/NP')
robocopy (Join-Path $Origen 'app') (Join-Path $Destino 'app') @comunes | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Falló la copia de app (robocopy devolvió $LASTEXITCODE)." }
robocopy (Join-Path $Origen 'server') $ServerDir @comunes /XD node_modules data logs /XF .env | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Falló la copia de server (robocopy devolvió $LASTEXITCODE)." }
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

# ── 8. IIS como proxy inverso ─────────────────────────────────────────────────
if ($SitioIIS) {
  Paso "Sitio de IIS '$SitioIIS'$(if ($HostIIS) { " para $HostIIS" })"
  $appcmd = "$env:windir\System32\inetsrv\appcmd.exe"
  if (-not (Test-Path $appcmd)) { throw 'IIS no está instalado en este servidor.' }
  if (-not (Test-Path "$env:windir\System32\inetsrv\rewrite.dll")) { throw 'Falta el módulo URL Rewrite de IIS (https://www.iis.net/downloads/microsoft/url-rewrite). Instalalo y volvé a correr el script.' }
  if (-not (Test-Path "$env:ProgramFiles\IIS\Application Request Routing")) { throw 'Falta Application Request Routing (ARR) de IIS (https://www.iis.net/downloads/microsoft/application-request-routing). Instalalo y volvé a correr el script.' }
  Import-Module WebAdministration
  # Habilita el proxy de ARR (es la única opción global que se toca; no cambia otros sitios del servidor).
  [void](Invoke-Nativo $appcmd @('set', 'config', '-section:system.webServer/proxy', '/enabled:True', '/commit:apphost'))
  # Permite que el sitio avise a Node que la conexión original fue https (si ya estaba, appcmd avisa y sigue).
  [void](Invoke-Nativo $appcmd @('set', 'config', '-section:system.webServer/rewrite/allowedServerVariables', "/+[name='HTTP_X_FORWARDED_PROTO']", '/commit:apphost'))

  # Certificado para https
  $cert = $null
  if ($HostIIS) {
    if ($CertThumbprint) {
      $cert = Get-Item ("Cert:\LocalMachine\My\" + ($CertThumbprint -replace '\s', '')) -ErrorAction SilentlyContinue
      if (-not $cert) { throw "No encuentro el certificado $CertThumbprint en Equipo local → Personal." }
    } else {
      $comodin = '*.' + (($HostIIS -split '\.', 2)[1])
      $cert = Get-ChildItem Cert:\LocalMachine\My | Where-Object {
        $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date) -and
        (@($_.DnsNameList | ForEach-Object { $_.Unicode }) | Where-Object { $_ -eq $HostIIS -or $_ -eq $comodin })
      } | Sort-Object NotAfter -Descending | Select-Object -First 1
    }
    if ($cert) {
      Info "Certificado: $($cert.Subject) · vence $($cert.NotAfter.ToString('dd/MM/yyyy'))"
      $dias = [int]($cert.NotAfter - (Get-Date)).TotalDays
      if ($dias -le 60) { Aviso "El certificado vence en $dias días: cuando se renueve, volvé a correr el script para enlazar el nuevo." }
    } else {
      Aviso "No hay un certificado vigente para $HostIIS en Equipo local → Personal: el sitio queda solo con http."
    }
  }

  # web.config: con https, primero redirige http → https; después reenvía todo a Node.
  $iisDir = Join-Path $Destino 'iis'
  New-Item -ItemType Directory -Force -Path $iisDir | Out-Null
  $reglaHttps = ''
  if ($cert) {
    $reglaHttps = @"
        <rule name="ALG CORE http a https" stopProcessing="true">
          <match url="(.*)" />
          <conditions><add input="{HTTPS}" pattern="off" /></conditions>
          <action type="Redirect" url="https://{HTTP_HOST}/{R:1}" redirectType="Permanent" />
        </rule>
"@
  }
  $proto = 'http'
  if ($cert) { $proto = 'https' }
  $webConfig = @"
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
$reglaHttps        <rule name="ALG CORE a Node" stopProcessing="true">
          <match url="(.*)" />
          <serverVariables>
            <set name="HTTP_X_FORWARDED_PROTO" value="$proto" />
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

  # Sitio y enlaces
  if (-not (Get-Website -Name $SitioIIS -ErrorAction SilentlyContinue)) {
    if ($HostIIS) { New-Website -Name $SitioIIS -PhysicalPath $iisDir -HostHeader $HostIIS -Port 80 | Out-Null }
    else { New-Website -Name $SitioIIS -PhysicalPath $iisDir -Port 80 | Out-Null }
    Info 'Sitio creado.'
  } else {
    Set-ItemProperty "IIS:\Sites\$SitioIIS" -Name physicalPath -Value $iisDir
    if ($HostIIS -and -not (Get-WebBinding -Name $SitioIIS -Protocol http -Port 80 -HostHeader $HostIIS)) {
      New-WebBinding -Name $SitioIIS -Protocol http -Port 80 -HostHeader $HostIIS | Out-Null
    }
    Info 'Sitio existente actualizado.'
  }
  if ($cert) {
    $enlace = Get-WebBinding -Name $SitioIIS -Protocol https -Port 443 -HostHeader $HostIIS
    if (-not $enlace) {
      New-WebBinding -Name $SitioIIS -Protocol https -Port 443 -HostHeader $HostIIS -SslFlags 1 | Out-Null   # 1 = SNI
      $enlace = Get-WebBinding -Name $SitioIIS -Protocol https -Port 443 -HostHeader $HostIIS
    }
    $enlace.AddSslCertificate($cert.Thumbprint, 'My')
    Info "Enlace https://$HostIIS con el certificado $($cert.Thumbprint)."
  }
  if ((Get-Website -Name $SitioIIS).State -ne 'Started') { Start-Website -Name $SitioIIS }

  # Prueba a través de IIS (este servidor resuelve el nombre por DNS o por su archivo hosts)
  if ($HostIIS) {
    $urlPrueba = "${proto}://$HostIIS/api/salud"
    try { $r = Invoke-RestMethod -Uri $urlPrueba -TimeoutSec 10; if ($r.ok) { Info "IIS responde: $urlPrueba" } }
    catch { Aviso "No pude probar $urlPrueba desde el servidor ($($_.Exception.Message)). Probalo desde un navegador." }
  }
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
