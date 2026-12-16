#!/bin/sh
# Build the j7velte bring-up report image. No flash, no storage, no payload.
set -eu
cd "$(dirname "$0")"
mkdir -p outhello
: "${CC:=gcc}"
: "${LD:=ld}"
: "${OBJCOPY:=objcopy}"
CFLAGS="-c -O2 -ffreestanding -fno-builtin -fno-stack-protector -fno-pic -fno-pie -nostdlib -fno-asynchronous-unwind-tables -mgeneral-regs-only -march=armv8-a -Wall -Wextra -Werror"
"${CC}" $CFLAGS hello.S -o outhello/hello.o
"${CC}" $CFLAGS hello.c -o outhello/hello_c.o
"${CC}" $CFLAGS display_console.c -o outhello/display_console.o
"${LD}" -static -T hello.ld --build-id=none outhello/hello.o outhello/hello_c.o outhello/display_console.o -o outhello/hello.elf
"${OBJCOPY}" -O binary outhello/hello.elf outhello/Image
python3 - <<'PY'
from pathlib import Path
import struct
p = Path('outhello/Image').read_bytes()
assert p[56:60] == b'ARMd', 'not an arm64 Image'
assert struct.unpack_from('<Q', p, 8)[0] == 0x205000
assert struct.unpack_from('<Q', p, 16)[0] == 0
assert len(p) <= 0x10000
print(f'outhello/Image: {len(p)} bytes; Samsung legacy Image header OK')
PY
