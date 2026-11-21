param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$completedReceipt = Join-Path $PSScriptRoot 'legacy-cleanup-receipt.json'
if (Test-Path -LiteralPath $completedReceipt -PathType Leaf) {
    $prior = Get-Content -LiteralPath $completedReceipt -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($prior.applied) {
        [pscustomobject]@{ already_applied = $true; original_logical_bytes = $prior.local_bytes; receipt_preserved = $true } | ConvertTo-Json -Compress
        exit 0
    }
}
$sgRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$stateRoot = Join-Path $sgRoot 'transition-20261115'
$archiveRoot = Join-Path $stateRoot 'archive-work'
$proof = Get-Content -LiteralPath (Join-Path $archiveRoot 'remote-verification.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$package = Get-Content -LiteralPath (Join-Path $archiveRoot 'package.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$runtime = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'runtime-independent-review.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $proof.verified -or $proof.sample_only -or $proof.full_members_verified -ne 5341 -or $proof.full_bytes_verified -ne 4656545507) { throw 'Remote full verification missing' }
if ((Get-FileHash -LiteralPath (Join-Path $archiveRoot 'package.json') -Algorithm SHA256).Hash.ToLowerInvariant() -ne $proof.package_sha256) { throw 'Archive receipt binding mismatch' }
if (-not $runtime.passed -or -not $runtime.legacy_dependency_free) { throw 'New runtime independence not verified' }
if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'REUSE_AND_CONTENT_REVIEW.md') -PathType Leaf)) { throw 'Reuse record missing' }

function Assert-InSecondGeneration([string]$sgCandidate) {
    $sgResolved = [IO.Path]::GetFullPath($sgCandidate)
    if (-not $sgResolved.StartsWith($sgRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "Outside Second_Generation: $sgResolved" }
    return $sgResolved
}
foreach ($row in $runtime.source_files) {
    $p = Assert-InSecondGeneration (Join-Path (Join-Path $sgRoot 'english') $row.path)
    if (-not (Test-Path -LiteralPath $p -PathType Leaf) -or (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne $row.sha256) { throw "Runtime changed since independence proof: $($row.path)" }
}

$inventory = Get-Content -LiteralPath (Join-Path $archiveRoot 'inventory.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($inventory.hold_files.Count -gt 0) { throw 'Archive has unresolved holds' }
$known = @{}
foreach ($row in $inventory.files) { $known[[IO.Path]::GetFullPath($row.source)] = $row }
foreach ($row in $inventory.excluded) {
    if ($row.reason -ne 'rebuildable_environment_or_cache') { throw 'Unexpected excluded reason' }
    $known[(Assert-InSecondGeneration (Join-Path $sgRoot $row.path))] = $row
}
$targets = [Collections.Generic.List[string]]::new()
foreach ($name in @('previews','software_next','work','reviews','voice-evaluation','$root','%SystemDrive%')) {
    $p = Assert-InSecondGeneration (Join-Path $sgRoot $name)
    if (Test-Path -LiteralPath $p) { $targets.Add($p) }
}
$sgNames = @($inventory.files | ForEach-Object { if ($_.path -match '^harness/(sg-[^/]+)/') { $Matches[1] } } | Sort-Object -Unique)
foreach ($name in $sgNames) {
    $p = Assert-InSecondGeneration (Join-Path (Join-Path $sgRoot 'harness') $name)
    if (Test-Path -LiteralPath $p) { $targets.Add($p) }
}
$snap = Get-Content -LiteralPath (Join-Path $stateRoot 'legacy-root-snapshot.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$active = @('AGENTS.md','README.md','HANDOVER.md','STATUS.md','CONTINUE_BABYTALK_ENGLISH.md','HARNESS_TASK_EN_MIGRATION_001.md','HARNESS_TASK_EN_HOLIDAY_VERIFY_001.md')
foreach ($row in $snap.files) {
    if ($row.relative_path -in $active) { continue }
    $p = Assert-InSecondGeneration (Join-Path $sgRoot $row.relative_path)
    if (Test-Path -LiteralPath $p) { $known[$p] = $row; $targets.Add($p) }
}
$snapshotDir = Assert-InSecondGeneration (Join-Path $stateRoot 'legacy-root-originals')
if (Test-Path -LiteralPath $snapshotDir) { $targets.Add($snapshotDir) }

$checked = 0; $rebuildable = 0; $bytes = [long]0
foreach ($target in $targets) {
    $item = Get-Item -LiteralPath $target -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Reparse target: $target" }
    $entries = @($item)
    if ($item.PSIsContainer) { $entries = @(Get-ChildItem -LiteralPath $target -Recurse -Force) }
    foreach ($entry in $entries) {
        if (($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Reparse child: $($entry.FullName)" }
        if ($entry.PSIsContainer) { continue }
        $absolute = Assert-InSecondGeneration $entry.FullName
        if (-not $known.ContainsKey($absolute)) { throw "Unfrozen file; preserve all targets: $absolute" }
        $row = $known[$absolute]
        if ($entry.Length -ne $row.bytes) { throw "Changed size; preserve all targets: $absolute" }
        if ($row.sha256) {
            if ((Get-FileHash -LiteralPath $absolute -Algorithm SHA256).Hash.ToLowerInvariant() -ne $row.sha256) { throw "Changed hash; preserve all targets: $absolute" }
            $checked++
        } else { $rebuildable++ }
        $bytes += $entry.Length
    }
}
$receipt = [ordered]@{ action = 'legacy_cleanup'; applied = [bool]$Apply; archived_files_checked = $checked; rebuildable_files_checked = $rebuildable; local_bytes = $bytes; targets = @($targets); remote_archive_verified = $true; new_runtime_independent = $true; first_generation_modified = $false; hardware_review_preserved = $true }
# All target paths, children and archived hashes have been checked before the
# first deletion. Use this PowerShell process end-to-end for file operations.
if ($Apply) {
    foreach ($target in $targets) {
        $resolved = Assert-InSecondGeneration $target
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
$name = if ($Apply) { 'legacy-cleanup-receipt.json' } else { 'legacy-cleanup-preflight.json' }
$receipt | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PSScriptRoot $name) -Encoding UTF8
[pscustomobject]$receipt | Select-Object action,applied,archived_files_checked,rebuildable_files_checked,local_bytes | ConvertTo-Json -Compress
