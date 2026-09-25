$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$ApiDir = Join-Path $Root "apps\api"
$WebDir = Join-Path $Root "apps\web"
$Venv = Join-Path $ApiDir ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"

function Find-Python {
  $candidates = @(
    (Join-Path $env:USERPROFILE ".local\bin\python3.11.exe"),
    (Join-Path $env:USERPROFILE ".local\bin\python3.10.exe"),
    "python3.11",
    "python3.10",
    "python3",
    "python",
    "py"
  )
  foreach ($cmd in $candidates) {
    try {
      if ($cmd -match "\\|/" -and -not (Test-Path $cmd)) { continue }
      $ver = & $cmd -c "import sys; print(int(sys.version_info >= (3,10)))" 2>$null
      if ($LASTEXITCODE -eq 0 -and "$ver".Trim() -eq "1") { return $cmd }
    } catch {}
  }
  $uv = Get-Command uv -ErrorAction SilentlyContinue
  if ($uv) { return "uv-python" }
  throw "需要 Python 3.10+（或安装 uv）"
}

if (-not (Test-Path $Py)) {
  Write-Host "创建 Python 虚拟环境..."
  $python = Find-Python
  if ($python -eq "uv-python") {
    uv venv $Venv --python 3.11
  } elseif ($python -eq "py") {
    & py -3 -m venv $Venv
  } else {
    & $python -m venv $Venv
  }
}

Write-Host "安装后端依赖..."
& $Py -m pip install -r (Join-Path $ApiDir "requirements.txt") -q

if (-not (Test-Path (Join-Path $WebDir "node_modules"))) {
  Write-Host "安装前端依赖..."
  Push-Location $WebDir
  npm install
  Pop-Location
}

$api = Start-Process -FilePath $Py -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory $ApiDir -PassThru -WindowStyle Hidden
Write-Host "API  http://127.0.0.1:8000"
Write-Host "UI   http://127.0.0.1:5173"
Write-Host "Ctrl+C 会同时停止前后端。"

try {
  Push-Location $WebDir
  npm run dev
} finally {
  Pop-Location
  if ($api -and -not $api.HasExited) {
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
  }
}
