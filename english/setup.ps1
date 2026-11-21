param([string]$BasePython = 'C:\Users\26922\.local\bin\python3.12.exe', [switch]$Download)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
if (-not (Test-Path -LiteralPath $BasePython)) {throw 'Specify -BasePython with a Python 3.12 interpreter.'}
$demoPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $demoPython)) {
    & $BasePython -m venv (Join-Path $PSScriptRoot '.venv')
    if ($LASTEXITCODE -ne 0) {throw 'venv creation failed'}
}
if ($Download) {
    & $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'acquire.py')
    if ($LASTEXITCODE -ne 0) {throw 'Source/tool acquisition failed'}
}
& $demoPython -m pip install -r (Join-Path $PSScriptRoot 'requirements-lock.txt')
if ($LASTEXITCODE -ne 0) {throw 'Independent dependency installation failed'}
& $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'build.py')
if ($LASTEXITCODE -ne 0) {throw 'Actual native build failed'}
& $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'make_library.py')
if ($LASTEXITCODE -ne 0) {throw 'English library creation failed'}
& $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'generate_music.py')
if ($LASTEXITCODE -ne 0) {throw 'Complete music build failed'}
& $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'build_holiday_content.py')
if ($LASTEXITCODE -ne 0) {throw 'Holiday content actual nano preflight failed'}
& $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'build_talk_prompts_002.py')
if ($LASTEXITCODE -ne 0) {throw 'Talk notice actual nano preflight failed'}
& $demoPython -B -X utf8 (Join-Path $PSScriptRoot 'holiday_checks.py')
if ($LASTEXITCODE -ne 0) {throw 'Checks failed'}
