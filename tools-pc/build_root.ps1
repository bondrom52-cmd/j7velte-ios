$ErrorActionPreference = "Stop"
$gh = "C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"
$repoSlug = "bondrom52-cmd/ios-on7xelte"
$ref = "j7velte"
$work = "C:\Users\blaze\work\j7velte"

# GitHub cancels a job that cannot get a macos-15 (arm64) runner within ~15 min
# with "not acquired by Runner of type hosted". That is capacity, not our build,
# so just dispatch again until one lands.
$maxAttempts = 20
$okRun = $null

for ($attempt = 1; $attempt -le $maxAttempts -and $null -eq $okRun; $attempt++) {
    Write-Host ("=== root build attempt " + $attempt + "/" + $maxAttempts + " " + (Get-Date).ToString("HH:mm:ss") + " ===")
    $t0 = (Get-Date).ToUniversalTime()
    & $gh workflow run root.yml -R $repoSlug --ref $ref -f size=20G -f trim=on7xelte -f tweaks=sweet | Out-Null

    # The dispatch takes a few seconds to show up; pick the newest run created
    # at or after the dispatch so we never re-adopt the previous attempt.
    $id = $null
    for ($try = 0; $try -lt 20 -and $null -eq $id; $try++) {
        Start-Sleep -Seconds 6
        $id = (& $gh run list -R $repoSlug -w ios-root -L 3 --json databaseId,createdAt | python -c @"
import json,sys,datetime
t0=datetime.datetime.fromisoformat('$($t0.ToString('yyyy-MM-ddTHH:mm:ss'))'+'+00:00')
best=None
for r in json.load(sys.stdin):
    c=datetime.datetime.fromisoformat(r['createdAt'].replace('Z','+00:00'))
    if c>=t0-datetime.timedelta(seconds=30):
        if best is None or c>best[0]: best=(c,str(r['databaseId']))
print(best[1] if best else '')
"@).Trim()
        if ($id -eq "") { $id = $null }
    }
    if ($null -eq $id) { throw "dispatch produced no run" }
    Write-Host "run $id"

    while ($true) {
        $s = & $gh run view $id -R $repoSlug --json status,conclusion | ConvertFrom-Json
        if ($s.status -eq "completed") { break }
        Start-Sleep -Seconds 30
    }

    if ($s.conclusion -eq "success") {
        $okRun = $id
        Write-Host "root image built by run $okRun"
        break
    }

    $steps = (& $gh api ("repos/" + $repoSlug + "/actions/runs/" + $id + "/jobs") --jq '.jobs[0].steps | length') 2>$null
    $nsteps = 0
    [int]::TryParse(($steps | Select-Object -First 1).ToString().Trim(), [ref]$nsteps) | Out-Null

    if ($nsteps -eq 0) {
        # No step ever ran: GitHub never handed us a runner, whatever the
        # conclusion says ("cancelled" or, since Dec 2026, "failure").
        Write-Host ("run " + $id + " never got a runner (" + $s.conclusion + "); retrying")
        Start-Sleep -Seconds 60
        continue
    }

    Write-Host ("run " + $id + " ended " + $s.conclusion + " after " + $nsteps + " steps - stopping for diagnosis")
    break
}

if ($null -eq $okRun) { throw "no successful ios-root build" }

# --- download ---
$adir = Join-Path $work ("artifacts\ios-root-" + $okRun)
Remove-Item -Recurse -Force $adir -ErrorAction SilentlyContinue
& $gh run download $okRun -R $repoSlug -D $adir -n ios-root | Out-Null
Get-ChildItem $adir | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } } | Format-Table -AutoSize
Get-Content (Join-Path $adir "SHA256SUMS") | Write-Host
Write-Host ("downloaded to " + $adir)

