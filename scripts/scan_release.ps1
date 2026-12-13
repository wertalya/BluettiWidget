param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
$target = Get-Item -LiteralPath $Path
$scanner = Get-ChildItem "$env:ProgramData\Microsoft\Windows Defender\Platform\*\MpCmdRun.exe" |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$scanner) { throw 'Microsoft Defender unavailable' }
$status = Get-CimInstance -Namespace root/Microsoft/Windows/Defender -ClassName MSFT_MpComputerStatus
if (!$status.AntivirusEnabled -or !$status.AntivirusSignatureLastUpdated -or
    $status.AntivirusSignatureLastUpdated -lt (Get-Date).AddDays(-2)) {
    throw 'Defender disabled or signatures outdated'
}
function Get-ReleaseInventory {
    Get-ChildItem -LiteralPath $target.FullName -Recurse -File |
        Sort-Object FullName | ForEach-Object {
            $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
            if ($hash -eq '25398cb5a195779cdb4e2ee5de17e99e96d131841646471ae2d752fede61c91b') {
                throw 'Blocked 0.4.4 installer'
            }
            "$hash  $($_.FullName)"
        }
}
$before = @(Get-ReleaseInventory)
if (!$before.Count) { throw 'Empty scan target' }
& $scanner.FullName -Scan -ScanType 3 -File $target.FullName -DisableRemediation
if ($LASTEXITCODE -ne 0) { throw "Defender scan failed or found a threat ($LASTEXITCODE)" }
if (Compare-Object $before @(Get-ReleaseInventory)) { throw 'Files changed during scan' }
Write-Host "Defender $($status.AntivirusSignatureVersion) checked $($target.FullName)"
