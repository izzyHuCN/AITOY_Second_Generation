param([ValidateSet('christmas','halloween')][string]$Holiday='christmas')
$ErrorActionPreference='Stop'
$sampleLauncher=Join-Path $PSScriptRoot '..\..\english\run.ps1'
if (-not (Test-Path -LiteralPath $sampleLauncher)) { throw 'This content pack needs the existing Second_Generation/english runtime. Run from the original project folder.' }
& $sampleLauncher -Holiday $Holiday -CardRoot $PSScriptRoot -Log
exit $LASTEXITCODE
