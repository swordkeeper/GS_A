param([string]$Name)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$config = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'config.json') | ConvertFrom-Json
$paths = $config.PSObject.Properties | Where-Object { $_.Value -is [string] }
if ($Name -and $Name -notin $paths.Name) { throw "Unknown path key: $Name" }
foreach ($entry in $paths) {
    if ($Name -and $entry.Name -ne $Name) { continue }
    $rel = $entry.Value
    if (!$rel -or $rel -match '(^/|:|\\|(^|/)\.\.(/|$))') { throw "Invalid relative path: $rel" }
    $path = Join-Path $root $rel
    if (!(Test-Path -LiteralPath $path)) { throw "Missing: $rel" }
    if ($Name) { $path } else { "$($entry.Name) = $rel" }
}
