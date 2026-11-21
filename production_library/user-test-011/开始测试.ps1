param(
    [ValidateSet('christmas','halloween')][string]$Holiday = 'christmas',
    [switch]$Check,
    [switch]$SaveASRSamples
)
$ErrorActionPreference = 'Stop'
$generationRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$runPath = Join-Path $generationRoot 'english\run.ps1'
if ($Check) {
    & $runPath -Check -CardRoot $PSScriptRoot
} else {
    & $runPath -Holiday $Holiday -Log -CardRoot $PSScriptRoot -SaveASRSamples:$SaveASRSamples
}
exit $LASTEXITCODE
