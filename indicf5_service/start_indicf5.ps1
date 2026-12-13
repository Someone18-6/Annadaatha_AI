# Starts the language-aware Annadaatha IndicF5 service in the EXISTING IndicF5 environment. Installs nothing, regenerates nothing.
# It listens on the same port (8765) as the old single-reference indicf5_http_server.py, so stop that one first (Ctrl+C in its window).
$ErrorActionPreference = 'Stop'
if (-not $env:INDICF5_MODEL_DIR)  { $env:INDICF5_MODEL_DIR  = 'C:\AI4Bharat-TTS\model' }
if (-not $env:INDICF5_REF_DIR)    { $env:INDICF5_REF_DIR    = 'C:\AI4Bharat-TTS\tts_refs' }
if (-not $env:INDICF5_TOKEN_FILE) { $env:INDICF5_TOKEN_FILE = 'C:\AI4Bharat-TTS\indicf5_api_token.txt' }   # the token is read from this file; it is never printed
if (-not $env:INDICF5_HOST)       { $env:INDICF5_HOST = '0.0.0.0' }
if (-not $env:INDICF5_PORT)       { $env:INDICF5_PORT = '8765' }
$python = 'C:\AI4Bharat-TTS\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Python venv not found: $python" }
if (-not (Test-Path $env:INDICF5_MODEL_DIR)) { throw "Model directory not found: $($env:INDICF5_MODEL_DIR)" }
if (-not $env:INDICF5_API_TOKEN -and -not (Test-Path $env:INDICF5_TOKEN_FILE)) { throw "No token: $($env:INDICF5_TOKEN_FILE) not found and INDICF5_API_TOKEN is not set." }
$busy = Get-NetTCPConnection -LocalPort ([int]$env:INDICF5_PORT) -State Listen -ErrorAction SilentlyContinue
if ($busy) { throw "Port $($env:INDICF5_PORT) is already in use (process id $($busy[0].OwningProcess)). Stop the old IndicF5 server first." }
New-Item -ItemType Directory -Force -Path $env:INDICF5_REF_DIR | Out-Null
& $python (Join-Path $PSScriptRoot 'server.py')
