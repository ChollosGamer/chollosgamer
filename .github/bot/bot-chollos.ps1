# Bot de ChollosGamer para el canal de Telegram @chollosgamerweb
# Se ejecuta en GitHub Actions (.github/workflows/bot-telegram.yml) a las 10:00 y 17:15; ya no necesita el PC.
# La web manda: el bot lee chollosgamer.es y publica en el canal lo NUEVO que aparezca en ella,
# siempre con enlace a la web (nunca directo a las tiendas):
#   - tarjetas de "Juegos gratis esta semana" (portada, #gratis-semana)
#   - tarjetas de "Ofertas de la semana" (portada, #ofertas; solo las 10 que se ven, no las de reserva)
#   - ofertas de consola (/ps5/#ofertas y /switch/#ofertas)
#   - guías nuevas (las que aparecen en sitemap.xml)
#   - soluciones a errores y fichas de requisitos nuevas (sitemap, solo las añadidas después del 10 dic 2026)
# Cada mensaje lleva la vista previa grande de la web y, en PC, el total pagando con tarjeta.
# Cada ejecución publica UN mensaje resumen con todo lo nuevo, por secciones (se parte si pasa de 3900 caracteres).
# No repite nada (estado.json) y no publica nada caducado (data-caduca).
# Uso:  powershell -ExecutionPolicy Bypass -File bot-chollos.ps1               (publica)
#       powershell -ExecutionPolicy Bypass -File bot-chollos.ps1 -Prueba       (solo enseña los mensajes)
#       powershell -ExecutionPolicy Bypass -File bot-chollos.ps1 -Inicializar [-YaPublicado 'Strange Antiquities']
#         (marca como ya publicadas las guías actuales y lo que contenga esos textos, sin publicar nada)
param([switch]$Prueba, [switch]$Inicializar, [string[]]$YaPublicado = @())

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Aqui     = Split-Path -Parent $MyInvocation.MyCommand.Path
$Raiz     = Split-Path -Parent $Aqui                      # carpeta Web Gamer
$Estado   = Join-Path $Aqui 'estado.json'
$Registro = Join-Path $Aqui 'registro.txt'
if ($env:BOT_ESTADO)   { $Estado   = $env:BOT_ESTADO }     # en GitHub Actions el estado vive en la rama bot-estado
if ($env:BOT_REGISTRO) { $Registro = $env:BOT_REGISTRO }
$Canal    = '@chollosgamerweb'
$Web      = 'https://chollosgamer.es'

function Log($t) { $l = "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $t"; Write-Host $l; Add-Content -Path $Registro -Value $l -Encoding UTF8 }
function Html($t) { return ($t -replace '&','&amp;' -replace '<','&lt;' -replace '>','&gt;') }
function Texto($h) { return ([Net.WebUtility]::HtmlDecode(($h -replace '<br\s*/?>',' ' -replace '<[^>]+>','')) -replace '\s+',' ').Trim() }
function Bajar($url) { $c = New-Object Net.WebClient; $c.Encoding = [Text.Encoding]::UTF8; $c.Headers.Add('User-Agent','ChollosGamerBot'); return $c.DownloadString($url) }
function Primero($patron, $texto) { $m = [regex]::Match($texto, $patron, 'Singleline'); if ($m.Success) { return $m.Groups[1].Value } else { return '' } }

$publicado = @()
if (Test-Path $Estado) { $publicado = @((Get-Content $Estado -Raw -Encoding UTF8 | ConvertFrom-Json).publicado) }

function Enviar($texto) {
  if ($Prueba) { Write-Host "----- (PRUEBA, no se publica) -----`n$texto`n"; return $true }
  if ($env:TELEGRAM_TOKEN) {
    $token = $env:TELEGRAM_TOKEN.Trim()                    # GitHub Actions: secreto del repositorio
  } else {
    $archivo = Get-ChildItem -Path $Raiz -Filter 'telegram-token*' -File | Select-Object -First 1
    if (-not $archivo) { Log 'ERROR: no encuentro el token'; return $false }
    $token = (Get-Content $archivo.FullName -Raw).Trim()
  }
  # Vista previa grande de la portada de la web (su imagen de compartir), encima del texto
  $vista = @{ url = "$Web/"; prefer_large_media = $true; show_above_text = $true }
  $cuerpo = @{ chat_id = $Canal; text = $texto; parse_mode = 'HTML'; link_preview_options = $vista } | ConvertTo-Json -Depth 4
  try {
    $r = Invoke-RestMethod -Method Post -Uri "https://api.telegram.org/bot$token/sendMessage" -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($cuerpo))
    return [bool]$r.ok
  } catch { Log "ERROR al publicar: $($_.Exception.Message -replace [regex]::Escape($token), '***')"; return $false }
}

$items = New-Object System.Collections.ArrayList   # todo lo que hay ahora en la web: seccion, clave, linea
$ahora = [DateTimeOffset]::Now

function Hasta($fin) { $m = [regex]::Match($fin, '(hasta .+)$'); if ($m.Success) { return $m.Groups[1].Value } else { return $fin } }

# 1) Ofertas: portada (juegos gratis + ofertas de PC) y páginas de PS5 y Switch
function LeerOfertas($html, $seccion, $etiqueta, $maxOfertas) {
  $vistas = 0
  $bloques = [regex]::Split($html, '(?=<div class="oferta[ "])')
  foreach ($b in $bloques) {
    if ($b -notmatch '^<div class="oferta') { continue }
    $b = ($b -split '</section>')[0]
    $caduca = Primero 'data-caduca="([^"]+)"' $b
    if ($caduca) { try { if ([DateTimeOffset]::Parse($caduca) -le $ahora) { continue } } catch {} }
    $nombre = Texto (Primero '<h3>(.*?)</h3>' $b)
    if (-not $nombre) { continue }
    $fin = Texto (Primero '<p class="oferta-fin">(.*?)</p>' $b)
    if ($b -match '^<div class="oferta gratis-item') {
      $tienda = Texto (Primero '<span class="precio-tipo">(.*?)</span>' $b)
      $extra = @(@($tienda, (Hasta $fin)) | Where-Object { $_ })
      $l = "• $(Html $nombre)"
      if ($extra.Count) { $l += " ($(Html ($extra -join ', ')))" }
      [void]$items.Add([pscustomobject]@{ seccion = 'gratis'; clave = "gratis|$nombre|$caduca"; linea = $l })
    } else {
      # Igual que la web: solo cuentan las ofertas que se ven (las de reserva esperan su turno)
      $vistas++
      if ($maxOfertas -gt 0 -and $vistas -gt $maxOfertas) { continue }
      $oficial = Primero '<div class="precio-fila precio-oficial[^"]*">(.*?)</div>' $b
      $pOficial = Texto (Primero '<strong>(.*?)</strong>' $oficial)
      $tOficial = (Texto (Primero '<span class="precio-tipo">(.*?)</span>\s*<span class="precio">' $oficial)) -replace '^(Chollazo|Más barato)\s*','' -replace '^Tienda oficial\s*·\s*',''
      $chollo = Primero '<div class="precio-fila[^"]*chollazo[^"]*">(.*?)</div>' $b
      $pChollo = Texto (Primero '<strong>(.*?)</strong>' $chollo)
      $tChollo = (Texto (Primero '<span class="precio-tipo">(.*?)</span>\s*<span class="precio">' $chollo)) -replace '^Chollazo\s*',''
      $l = "• <b>$(Html $nombre)</b>"
      if ($pOficial) { $l += "`n   $(Html $pOficial)"; if ($tOficial) { $l += " ($(Html $tOficial))" } }
      if ($pChollo -and $pChollo -ne $pOficial) { $l += " → chollazo desde <b>$(Html $pChollo)</b>"; if ($tChollo) { $l += " ($(Html $tChollo))" } }
      # Total pagando con tarjeta (comisión incluida), si la web lo tiene en alguna fila
      $total = Primero '<span class="total-tarjeta">(.*?)</span>' $b
      if ($total) {
        $pTotal = (Texto (Primero '<strong>(.*?)</strong>' $total)) -replace '^desde\s*',''
        $tTotal = Texto (Primero '\(([^)]+)\)\s*$' $total)
        if ($pTotal) { $l += "`n   💳 Con tarjeta: $(Html $pTotal)"; if ($tTotal) { $l += " en $(Html $tTotal)" } }
      }
      [void]$items.Add([pscustomobject]@{ seccion = $seccion; clave = "oferta|$etiqueta$nombre|$caduca"; linea = $l })
    }
  }
}
$portada = Bajar "$Web/?v=$([DateTime]::UtcNow.Ticks)"
LeerOfertas $portada 'pc' '' 10
foreach ($c in @(@{ ruta = 'ps5'; etiqueta = '[PS5] ' }, @{ ruta = 'switch'; etiqueta = '[Switch] ' })) {
  try {
    $pagina = Bajar "$Web/$($c.ruta)/?v=$([DateTime]::UtcNow.Ticks)"
    $seccion = Primero '(<section id="ofertas".*?</section>)' $pagina
    if ($seccion) { LeerOfertas $seccion $c.ruta $c.etiqueta 0 }
  } catch { Log "AVISO: no he podido leer /$($c.ruta)/: $($_.Exception.Message)" }
}

# 2) Guías nuevas (sitemap)
$sitemap = Bajar "$Web/sitemap.xml?v=$([DateTime]::UtcNow.Ticks)"
foreach ($m in [regex]::Matches($sitemap, '<loc>([^<]+/articulos/[^<]+\.html)</loc>')) {
  $url = $m.Groups[1].Value
  $clave = "guia|$url"
  if ($publicado -contains $clave) { continue }
  $titulo = ''
  if (-not $Inicializar) { try { $titulo = Texto (Primero '<meta property="og:title" content="([^"]+)"' (Bajar $url)) } catch {} }
  if (-not $titulo) { $titulo = $url }
  [void]$items.Add([pscustomobject]@{ seccion = 'guia'; clave = $clave; linea = "• <a href=`"$(Html $url)`">$(Html $titulo)</a>" })
}

# 2b) Soluciones y fichas de requisitos nuevas (sitemap). Solo las añadidas DESPUÉS del 10 dic 2026,
#     para no mandar de golpe las 52 guías y 104 fichas que ya había ese día.
$Corte = '2026-12-10'
foreach ($tipo in @(@{ id = 'solucion'; patron = '/soluciones/(?!index)[a-z0-9-]+\.html' }, @{ id = 'ficha'; patron = '/requisitos/[a-z0-9-]+/' })) {
  foreach ($m in [regex]::Matches($sitemap, '<loc>([^<]+' + $tipo.patron + ')</loc><lastmod>([0-9-]+)</lastmod>')) {
    $url = $m.Groups[1].Value
    if ($m.Groups[2].Value -le $Corte) { continue }
    $clave = "$($tipo.id)|$url"
    if ($publicado -contains $clave) { continue }
    $titulo = ''
    if (-not $Inicializar) { try { $titulo = Texto (Primero '<meta property="og:title" content="([^"]+)"' (Bajar $url)) } catch {} }
    if (-not $titulo) { $titulo = $url }
    [void]$items.Add([pscustomobject]@{ seccion = $tipo.id; clave = $clave; linea = "• <a href=`"$(Html $url)`">$(Html $titulo)</a>" })
  }
}

# Alex (10 dic 2026): el bot solo anuncia juegos gratis y chollos del día; las guías, soluciones y fichas no se anuncian.
# Siempre se enseña la lista COMPLETA de chollos vigentes (gratis, PC, PS5, Switch), con 🆕 en lo que aún no se había enviado.
# Por la mañana (antes de las 14:00 en Madrid) se envía siempre; por la tarde, solo si hay algo nuevo desde la mañana.
$horaMadrid = 12; try { $horaMadrid = [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTime]::UtcNow, 'Europe/Madrid').Hour } catch {}
$todos = @($items | Where-Object { $_.seccion -in @('gratis', 'pc', 'ps5', 'switch') })
$hayNuevo = @($todos | Where-Object { $publicado -notcontains $_.clave }).Count -gt 0
$nuevos = @()
if (-not $Inicializar -and ($horaMadrid -lt 14 -or $hayNuevo)) {
  $nuevos = $todos
  foreach ($it in $nuevos) { if ($publicado -notcontains $it.clave -and $it.linea.StartsWith('• ')) { $it.linea = '🆕 ' + $it.linea.Substring(2) } }
}
if ($Inicializar) { $nuevos = $todos }

# 3) Un solo mensaje resumen (partido entre secciones si pasa de $MaxLargo caracteres)
$MaxLargo = 3900
$Secciones = @(
  @{ id = 'gratis'; titulo = '🎁 <b>Gratis</b>';        enlace = "$Web/#gratis-semana" },
  @{ id = 'pc';     titulo = '💻 <b>PC</b>';            enlace = "$Web/#ofertas" },
  @{ id = 'ps5';    titulo = '🎮 <b>PS5</b>';           enlace = "$Web/ps5/#ofertas" },
  @{ id = 'switch'; titulo = '🕹️ <b>Switch</b>';        enlace = "$Web/switch/#ofertas" },
  @{ id = 'guia';   titulo = '📘 <b>Guías nuevas</b>';  enlace = '' },
  @{ id = 'solucion'; titulo = '🛠️ <b>Soluciones a errores</b>'; enlace = "$Web/soluciones/" },
  @{ id = 'ficha';  titulo = '🖥️ <b>¿Lo mueve tu PC? Fichas nuevas</b>'; enlace = "$Web/requisitos/" }
)
$Cabecera = "🔥 <b>Chollos de hoy en ChollosGamer</b>`n$Web"

# Trozos: cada sección es un trozo; si una sola no cabe, se parte por líneas (repitiendo su título)
$trozos = New-Object System.Collections.ArrayList
foreach ($s in $Secciones) {
  $suyos = @($nuevos | Where-Object { $_.seccion -eq $s.id })
  if (-not $suyos.Count) { continue }
  $pie = ''; if ($s.enlace) { $pie = "`n`n👉 $($s.enlace)" }
  $lineas = @(); $claves = @()
  foreach ($it in $suyos) {
    $candidato = (@($s.titulo) + $lineas + @($it.linea)) -join "`n`n"
    if ($lineas.Count -and ($Cabecera.Length + 2 + $candidato.Length + $pie.Length) -gt $MaxLargo) {
      [void]$trozos.Add([pscustomobject]@{ texto = ((@($s.titulo) + $lineas) -join "`n`n") + $pie; claves = $claves })
      $lineas = @(); $claves = @()
    }
    $lineas += $it.linea; $claves += $it.clave
  }
  [void]$trozos.Add([pscustomobject]@{ texto = ((@($s.titulo) + $lineas) -join "`n`n") + $pie; claves = $claves })
}

# Mensajes: se juntan trozos mientras quepan
$envios = New-Object System.Collections.ArrayList
$texto = $Cabecera; $claves = @()
foreach ($t in $trozos) {
  if ($claves.Count -and ($texto.Length + 2 + $t.texto.Length) -gt $MaxLargo) {
    [void]$envios.Add([pscustomobject]@{ texto = $texto; claves = $claves })
    $texto = "$Cabecera (sigue)"; $claves = @()
  }
  $texto += "`n`n" + $t.texto; $claves += $t.claves
}
if ($claves.Count) { [void]$envios.Add([pscustomobject]@{ texto = $texto; claves = $claves }) }

if ($Inicializar) {
  $marcar = @($nuevos | Where-Object { $c = $_.clave; ($_.seccion -in @('guia', 'solucion', 'ficha')) -or (@($YaPublicado | Where-Object { $c -like "*$_*" }).Count -gt 0) })
  $publicado += @($marcar | ForEach-Object { $_.clave })
  Log "Inicializado: $($marcar.Count) elementos marcados como ya publicados (no se ha enviado nada)."
} elseif ($envios.Count -eq 0) {
  Log 'Nada nuevo en la web.'
} else {
  foreach ($e in $envios) {
    if (Enviar $e.texto) {
      if (-not $Prueba) { $publicado += $e.claves; Log "Publicado resumen con $($e.claves.Count) elementos: $($e.claves -join ' ; ')"; Start-Sleep -Seconds 3 }
    } else { break }   # si falla, lo que quede se intenta en la próxima ejecución
  }
}
if (-not $Prueba) {
  $publicado = @($publicado | Select-Object -Last 500)
  [IO.File]::WriteAllText($Estado, (@{ publicado = $publicado } | ConvertTo-Json -Depth 3), (New-Object Text.UTF8Encoding $true))
}
