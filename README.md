# j7velte-ios

**Apple iOS (XNU) on the Samsung Galaxy J7 NXT/Neo (SM-J701F, `j7velte`) / J7 Prime (`on7xelte`) Exynos 7870 port.**

This repository is the complete j7velte hand-off snapshot: XNU patches, build
workflows, shim/loader, userland tools, notes, and the OrangeFox recovery
restore installer tooling + reference images. It is a standalone snapshot of
the public fork `bondrom52-cmd/ios-on7xelte` (branch `j7velte`).

## Quick start

- **Phone restore (`j7velte`)**: `recovery/README.md` - four < 4 GiB classic
  ZIPs (`iOS-j7velte-flash-part1..4.zip`) flashed in order from OrangeFox via
  `adb sideload` or from SD/OTG. They write BOOT (`boot_v34.img`; optional
  `boot_v41.img` touch kernel via `/sdcard/Fox/USE_V41_BOOT`), the GPU tail at
  J7WIN 20 GiB, and the 20 GiB HFSX iOS root image, verifying every slice by
  SHA-256. The big zips and the 20 GiB root/gzip are on the PC, not in git.
- **Reference images** in `recovery/boot/`: `boot_v34.img` (verified iOS home
  screen, display/lag fix, no touch), `boot_v41.img` (experimental MMS-438
  MIP4 touch driver + LDO34 regulator patch, not yet boot-tested),
  `on7tail.bin` (GPU userland libs + Mesa panfrost).
- **Recovery tooling**: `recovery/make_parts4.py` (zip builder),
  `recovery/check_parts4.py` (zip verifier), `recovery/zcopy.c` + `zcopy`
  (static aarch64 range-copy helper), `recovery/update-binary-p1..4.sh`
  (extracted installer scripts), `recovery/parts4-final-info.txt` (offsets).
- **PC helper scripts**: `tools-pc/` (`flash_boot.ps1`, `pack_boot.ps1`,
  `build_boot_from_run.ps1`, `pull_a5log.ps1`, `resume_touch.ps1`,
  `backup_j7win.py`, `fetch_root.py`, `write_root.py`, ...).
- **Full project log**: `NOTES.md` (includes the 2026-12-16 restore installer
  section with all hashes and the on-device test results).

## Repo layout

- `xnu/patches/` - all 214 XNU patches (`0001..0213`; j7velte board patches
  are trailing `0202..0213`)
- `.github/workflows/` - CI build workflows (`xnu.yml`, `mesa.yml`, ...)
- `shim/` - boot shim/loader (`j7velte/` variant)
- `tools/`, `docs/`, `research/`, `site/`, `STATUS.md`, `AGENTS.md`
- `recovery/`, `tools-pc/` - added for the recovery restore ZIP and PC helpers
- `docs/README-upstream.md` - original `ios-on7xelte` README (photos, general
  port architecture, upstream status)

## j7velte status

XNU boots on all 8 cores (`cpus=8`), mounts the HFS+ iOS root from `J7WIN`
(20 GiB + GPU tail), reaches the SpringBoard home screen with display/lag fixes
(`sweetfb_hz=30 sweetfb_2x=1 a5fb_noconsole=1`). Touch (Melfas MMS-438 on
i2c-3 `0x13840000`, PMIC LDO34 power) is implemented in patch `0213` /
`boot_v41.img` but not yet verified on device. See `NOTES.md` for details.

## Upstream README content

The original `ios-on7xelte` README (J7 Prime status, photos, architecture) is
preserved at [`docs/README-upstream.md`](docs/README-upstream.md).
