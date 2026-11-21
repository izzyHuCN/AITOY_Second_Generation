$ErrorActionPreference = 'Stop'
$sgRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$stateRoot = Join-Path $sgRoot 'transition-20261115'
$archiveRoot = Join-Path $stateRoot 'archive-work'
$proof = Get-Content -LiteralPath (Join-Path $archiveRoot 'remote-verification.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$runtimePath = Join-Path $PSScriptRoot 'runtime-independent-review.json'
$runtime = Get-Content -LiteralPath $runtimePath -Raw -Encoding UTF8 | ConvertFrom-Json
$legacy = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'legacy-cleanup-receipt.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $proof.verified -or -not $runtime.passed -or -not $legacy.applied) { throw 'Cleanup gates missing' }
$result = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot $runtime.result))
if (-not $result.StartsWith($PSScriptRoot + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid runtime result path' }
Copy-Item -LiteralPath $result -Destination (Join-Path $PSScriptRoot 'runtime-independent-result.json')
$targets = [Collections.Generic.List[string]]::new()
$package = Get-Content -LiteralPath (Join-Path $archiveRoot 'package.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($part in $package.parts) { $targets.Add((Join-Path $archiveRoot $part.name)) }
$targets.Add((Join-Path $archiveRoot 'redownload'))
$targets.Add((Join-Path $stateRoot 'archive-first-attempt'))
foreach ($dir in @(Get-ChildItem -LiteralPath $PSScriptRoot -Directory -Filter 'isolated-holiday-runtime*')) { $targets.Add($dir.FullName) }
$targets.Add((Join-Path $PSScriptRoot 'sku-review-halloween-only'))
$checked = [Collections.Generic.List[string]]::new(); $bytes = [long]0
foreach ($target in $targets) {
    $p = [IO.Path]::GetFullPath($target)
    if (-not $p.StartsWith($stateRoot + '\',[StringComparison]::OrdinalIgnoreCase)) { throw "Outside transition directory: $p" }
    if (-not (Test-Path -LiteralPath $p)) { continue }
    $item = Get-Item -LiteralPath $p -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Reparse target' }
    if ($item.PSIsContainer) {
        foreach ($child in @(Get-ChildItem -LiteralPath $p -Recurse -Force)) {
            if (($child.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Reparse child' }
            if (-not $child.PSIsContainer) { $bytes += $child.Length }
        }
    } else { $bytes += $item.Length }
    $checked.Add($p)
}
# Targets are fixed archive volumes or explicitly named disposable copies. The
# English runtime, models, hardware-review, research and proof ledgers stay.
foreach ($p in $checked) { Remove-Item -LiteralPath $p -Recurse -Force }
$runtime | Add-Member -NotePropertyName original_result -NotePropertyValue $runtime.result -Force
$runtime.result = 'runtime-independent-result.json'
$runtime | Add-Member -NotePropertyName isolated_copy_removed_after_review -NotePropertyValue $true -Force
$runtime | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $runtimePath -Encoding UTF8
[ordered]@{ applied = $true; temporary_logical_bytes = $bytes; targets = @($checked); proofs_preserved = $true; archive_remote_verified = $true; english_runtime_preserved = $true } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'archive-temp-cleanup-receipt.json') -Encoding UTF8
[pscustomobject]@{ removed_targets = $checked.Count; temporary_logical_bytes = $bytes } | ConvertTo-Json -Compress
