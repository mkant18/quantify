param(
  [Parameter(Mandatory=$true)][string]$Manifest,
  [Parameter(Mandatory=$true)][string]$OutputDirectory,
  [int]$ApiPort = 8877,
  [int]$WebPort = 5176
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$python = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
$manifestFull = (Resolve-Path -LiteralPath $Manifest -ErrorAction Stop).Path
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Output directory already exists' }
foreach ($port in @($ApiPort, $WebPort)) {
  $listeners = @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -EQ $port)
  if ($listeners.Count) { throw "Port $port is already in use" }
}
& $python -B -c 'import sys; from pathlib import Path; from eval.preflight import verify; verify(Path(sys.argv[1]).resolve())' $manifestFull
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed' }
New-Item -ItemType Directory -Path $OutputDirectory -ErrorAction Stop | Out-Null
$out = (Resolve-Path -LiteralPath $OutputDirectory).Path
$env:VITE_API_URL = "http://127.0.0.1:$ApiPort"
$apiArgs = @('-B','-m','eval.implementation_server','--manifest',"`"$manifestFull`"",'--port',"$ApiPort",'--receipt',"`"$out/api-receipt.json`"")
$api = Start-Process -FilePath $python -ArgumentList $apiArgs -WorkingDirectory $root -RedirectStandardOutput "$out/api-out.log" -RedirectStandardError "$out/api-error.log" -WindowStyle Hidden -PassThru
$vite = Join-Path $root 'web/node_modules/vite/bin/vite.js'
$web = Start-Process -FilePath 'node' -ArgumentList @("`"$vite`"",'--host','127.0.0.1','--port',"$WebPort",'--strictPort') -WorkingDirectory (Join-Path $root 'web') -RedirectStandardOutput "$out/web-out.log" -RedirectStandardError "$out/web-error.log" -WindowStyle Hidden -PassThru
@{ api_pid=$api.Id; web_pid=$web.Id; url="http://127.0.0.1:$WebPort"; manifest=$manifestFull } | ConvertTo-Json | Set-Content -LiteralPath "$out/processes.json" -Encoding utf8
Write-Output "Viewer: http://127.0.0.1:$WebPort (API $ApiPort). Processes: $out/processes.json"
