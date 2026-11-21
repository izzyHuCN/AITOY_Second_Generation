param([string]$InputDoc,[string]$OutputPdf)
$ErrorActionPreference='Stop'
$existing=@(Get-Process WINWORD -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
$word=$null
$doc=$null
$owned=$false
try {
    $word=New-Object -ComObject Word.Application
    $word.Visible=$false
    $word.DisplayAlerts=0
    $word.AutomationSecurity=3
    $newProcesses=@(Get-Process WINWORD -ErrorAction SilentlyContinue | Where-Object { $existing -notcontains $_.Id })
    $owned=($newProcesses.Count -eq 1)
    $renderPid=if ($owned) { $newProcesses[0].Id } else { 0 }
    if (-not $owned) { throw 'Word renderer is not an isolated process; user documents will not be touched.' }
    $doc=$word.Documents.Open($InputDoc,$false,$true,$false)
    [void]$doc.Fields.Update()
    $doc.Repaginate()
    $pages=$doc.ComputeStatistics(2)
    $doc.ExportAsFixedFormat($OutputPdf,17)
    Write-Output ('pages='+$pages+'; isolated_word_pid='+$renderPid)
} finally {
    if ($null -ne $doc) { $doc.Close(0); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) }
    if ($null -ne $word) {
        if ($owned) { $word.Quit() }
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
