param(
    [Parameter(Mandatory = $true)][string]$Ver,
    # The v34 set: without amfi_get_out_of_my_way/cs_enforcement_disable launchd is
    # CS_KILLED at first exec (panic "unexpected SIGKILL of launchd"), and without
    # sweetfb_2x/hz the panel is slow and tablet-scaled.  Never pack without these.
    [string]$Extra = "sweetfb_hz=30 sweetfb_2x=1 a5fb_noconsole=1 amfi_get_out_of_my_way=1 cs_enforcement_disable=1 unentitled_ios_sim_launch=1 launchd_unsecure_cache=1 assertions=0 wdt=-1 -wdt_no_pmu",
    [string]$KernelRun = "49295998583",
    [int]$Usb = 2,
    [int]$Cpus = 1,
    [switch]$NoSpam
)
$ErrorActionPreference = "Stop"
$work = "C:\Users\blaze\work\j7velte"
$repo = Join-Path $work "ios"
$loaderRun = "49162412779"

$bootArgs = "debug=0xc serial=3 cpus=" + $Cpus + " keepsyms=1 -enable_kprintf_spam -noprogress " +
    "rd=emmcroot0 emmcroot=J7WIN emmcwrite=1 rootrw=1 a5usb=" + $Usb
if ($NoSpam) { $bootArgs = $bootArgs.Replace("-enable_kprintf_spam ", "") }
if ($Extra) { $bootArgs = $bootArgs + " " + $Extra }

$kdir = Join-Path $work ("artifacts\xnu-" + $KernelRun)
$kernel = Join-Path $kdir "kernel.development.a5xelte"
if (-not (Test-Path $kernel)) { throw "kernel not found: $kernel" }

$adt = Join-Path $work "j7velte.adt"
if (-not (Test-Path $adt)) {
    & python (Join-Path $repo "tools\mkadt_j7velte.py") $adt
    if (-not (Test-Path $adt)) { throw "ADT build failed" }
}

$payload = Join-Path $work ("payload_v" + $Ver + ".bin")
Remove-Item -Force $payload -ErrorAction SilentlyContinue
& python (Join-Path $repo "tools\mkpayload.py") $kernel $adt $payload --cmdline $bootArgs
if (-not (Test-Path $payload)) { throw "mkpayload failed" }

$ldir = Join-Path $work ("artifacts\shim-" + $loaderRun)
$loader = [IO.File]::ReadAllBytes((Join-Path $ldir "Image"))
$pl = [IO.File]::ReadAllBytes($payload)
if ($loader.Length -gt 0x10000) { throw "loader overlaps EMBED_OFFSET" }

$img = New-Object byte[] (0x10000 + $pl.Length)
[Array]::Copy($loader, 0, $img, 0, $loader.Length)
[Array]::Copy($pl, 0, $img, 0x10000, $pl.Length)
$embedded = Join-Path $work ("kernel_v" + $Ver + ".img")
[IO.File]::WriteAllBytes($embedded, $img)

$boot = Join-Path $work ("boot_v" + $Ver + ".img")
Remove-Item -Force $boot -ErrorAction SilentlyContinue
& python (Join-Path $work "repack.py") --image $embedded --out $boot
if (-not (Test-Path $boot)) { throw "repack failed" }
$sha = (Get-FileHash $boot -Algorithm SHA256).Hash
Write-Host ("boot_v" + $Ver + ".img " + (Get-Item $boot).Length + " bytes sha256 " + $sha)
Write-Host ("boot args: " + $bootArgs)
