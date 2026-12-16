# shim/j7velte

J7 NXT / J7 Neo (SM-J701F, `j7velte`, Exynos 7870) adaptation of `shim/on7xelte`.

## Shared with on7xelte (same SoC, verified against the j7velte device tree)
| Block | Address |
|---|---|
| DECON | `0x14830000` |
| DSIM | `0x14800000` |
| SYSMMU_DISP | `0x14860000` |
| DISP_CMU | `0x148D0000` |
| MIF_CMU | `0x10460000` |
| DISP_POWER | `0x10484020` |
| bootloader FB | `0x67000000` (from `s3cfb.bootloaderfb`) |

## Changed for j7velte
| Item | on7xelte | j7velte |
|---|---|---|
| panel | 1080x1920, stride 4320 | **720x1280, stride 2880** |
| RAM window | `0x80000000..0xa0000000` | **`0x90000000..0xae000000`** |
| depth of carve-outs | — | crypto 8 MiB @ `0x80000000`, video_* to `0x89400000`, modem_if @ `0xb0000000`, MFC @ `0xae600000` |

## Panel and display controller (verified 2026-12-13, OrangeFox dmesg + 7870 source)
- Panel driver: `ea8061s_j7lite_lcd_ctrl.c`, `lcdtype 0x430000`, **`ea8061s_hd`, 720x1280**.
- DSIM `14800000`: 4 data lanes, **VIDEO mode** (`mipi-dsi driver(VIDEO mode)`),
  `gate_dispaud_dsim0` 99 MHz, `p1_disp_pll` 64 MHz, eclk 66 MHz.
- DECON `14830000`: `ver4, max win3, video mode, hw trigger`, `dsi mode 0`.
- fb0: `virtual_size 720,2560` (double buffer), **stride 2880**, 32 bpp,
  so S-Boot's scanout is `0x67000000..0x67708000`.
- DSIM frame events in `/d/decon/debug` run at 16.6 ms (60 Hz) while the
  recovery kernel owns the panel, so a 720x1280 video-mode pipeline is normal
  for this board.
- **Debug channel found:** `mount -t debugfs none /d` works in OrangeFox and
  exposes `/d/decon/{debug,event0,unmask,disp_dump}`. `/d/decon/debug` prints
  the ABD state and the DSIM/VSYNC event log.
- Register offsets live in `regs-decon.h` / `regs-dsim.h` of
  `samsungexynos7870/android_kernel_samsung_exynos7870` (`decon_7870/`).
  Note `VIDTCON4` (0x620) = `LINEVAL<<16 | HOZVAL`, `VIDINTCON0` = 0x500,
  and video mode wants `VIDOUTCON0` bit23 = 0 (RGBIF) + bit24 (LCD_ON).

## The one-frame display window (measured)
- Reports v3, v4, v6, v7 all show the framebuffer content as it was roughly
  `console clear + 3 text lines` after hand-off, then nothing. v5 (no clear,
  small writes, plus a `CNTPCT/CNTFRQ` read) showed nothing at all.
- Conclusion: the visible window is **~30 ms** and the full-screen clear
  (3.6 MiB of strongly ordered stores at MMU off) consumes most of it.
  Draw the whole report first, with per-line black boxes instead of a clear.
- v7 dumps DECON/DSIM registers and immediately runs the kernel's own takeover
  step (`VIDCON0 |= ENVID|ENVID_F`, then `DECON_UPDATE = 1`) before flooding a
  magenta block, to test whether that alone revives the scanout.

## Not yet verified
- `LOG_BASE 0x469ff000` is inherited from on7xelte. j7velte's `bootargs` say
  `ess_setup=0x46000000` and `sec_debug.base=0x100000@0x46e8e000`, so the real
  Samsung log page may differ. Worst case: no `/proc/last_kmsg`, display console
  still works.
- Panel power/DSI timing: the shim keeps S-Boot's scanout
  (`ON7_KEEP_SBOOT_SCANOUT=1`), so the panel is expected to stay in the mode the
  bootloader set. If the panel never lights, that assumption is the first suspect.
- Touch (`melfas,mms_ts` @ i2c 0x13840000, irq via pinctrl) and keypad
  (`coreriver,tc300-keypad` @ 0x13850000) need their own HID glue; not in this shim.
