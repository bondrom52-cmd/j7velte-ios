/* SPDX-License-Identifier: GPL-2.0-only
 * j7velte bring-up report, revision 15.
 *
 * v14 proved the console works: all six rows drew, including "TEN TICKS OK
 * 5S", so the panel keeps scanning for the whole five-second loop and the
 * DECON re-arm is not needed more than once.  (The white ladder of bars was
 * invisible because white bars on S-Boot's white splash are white.)
 *
 * What is left is legibility.  At scale 3 the glyphs are 15x21 pixels and the
 * black cell background I added did not appear on the panel, so the text reads
 * as blobs.  v15 therefore:
 *   - draws glyph pixels only, in colour, at scale 4 (20x28 pixels each),
 *   - prints the six hand-off registers in blue,
 *   - and paints three 64x64 squares at the bottom - 0xff000000, 0xffffffff,
 *     0xffff0000 - which identify the pixel polarity beyond argument.
 *
 * Squares, left to right: pixel 1, 2, 3.  If square 1 looks black the window
 * is plain ARGB8888 and only the glyph scale was at fault.  If square 1 looks
 * white and square 2 black, the window inverts luminance and the console must
 * be written with inverted values.
 */
#include <stdint.h>

void a5_display_text_colour(unsigned row, const char *s, uint32_t colour);

#define FB_BASE   0x67000000UL
#define FB_WIDTH  720U
#define DECON     0x14830000UL
#define DSIM      0x14800000UL

#define RED   0xffff0000U
#define BLUE  0xff0000ffU
#define GREEN 0xff00ff00U

static uint32_t rd(uintptr_t a) { return *(volatile uint32_t *)a; }

static uint64_t cntpct(void)
{
    uint64_t v;
    __asm__ volatile("mrs %0, cntpct_el0" : "=r"(v));
    return v;
}

static uint32_t cntfrq(void)
{
    uint64_t v;
    __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(v));
    return (uint32_t)v;
}

static void wait_ms(uint32_t frq, uint32_t ms)
{
    uint64_t start = cntpct();
    uint64_t ticks = (uint64_t)frq * ms / 1000U;
    while (cntpct() - start < ticks)
        __asm__ volatile("yield");
    __asm__ volatile("" ::: "memory");
}

static void square(unsigned x0, unsigned y0, unsigned size, uint32_t colour)
{
    volatile uint32_t *fb = (volatile uint32_t *)(uintptr_t)FB_BASE;
    for (unsigned y = y0; y < y0 + size; ++y) {
        volatile uint32_t *p = fb + y * FB_WIDTH + x0;
        for (unsigned x = 0; x < size; ++x)
            p[x] = colour;
    }
    __asm__ volatile("dsb sy" : : : "memory");
}

static char *cat(char *p, const char *s) { while (*s) *p++ = *s++; return p; }

static char *hex32(char *p, uint32_t v)
{
    static const char d[] = "0123456789ABCDEF";
    *p++ = '0'; *p++ = 'X';
    for (int i = 7; i >= 0; --i) *p++ = d[(v >> (i * 4)) & 0xf];
    *p = 0;
    return p;
}

void a5_hello(volatile uint64_t *status)
{
    (void)status;
    const uint32_t frq = cntfrq() ? cntfrq() : 1000000U;

    static const struct { const char *name; uintptr_t addr; } regs[] = {
        { "CLKCTRL ", DSIM + 0x10 },
        { "DPHY    ", DSIM + 0x08 },
        { "CONFIG  ", DSIM + 0x30 },
        { "RESOL   ", DSIM + 0x20 },
        { "VPORCH  ", DSIM + 0x24 },
        { "VIDCON0 ", DECON + 0x0000 },
    };
    const unsigned n = sizeof(regs) / sizeof(regs[0]);
    uint32_t val[6];
    for (unsigned i = 0; i < n; ++i) {
        val[i] = rd(regs[i].addr);
        __asm__ volatile("" ::: "memory");
    }

    a5_display_text_colour(0, "J7VELTE V15", RED);
    wait_ms(frq, 60);
    a5_display_text_colour(1, "0123456789 ABCDEF", RED);
    wait_ms(frq, 60);
    a5_display_text_colour(2, "READABLE TEXT", GREEN);
    wait_ms(frq, 60);

    char b[40];
    for (unsigned i = 0; i < n; ++i) {
        char *p = cat(b, regs[i].name);
        hex32(p, val[i]);
        a5_display_text_colour(4 + i, b, BLUE);
        wait_ms(frq, 60);
    }

    a5_display_text_colour(11, "SQ1 SQ2 SQ3", RED);
    wait_ms(frq, 60);
    square(60, 1150, 64, 0xff000000U);   /* SQ1: black in ARGB8888 */
    square(300, 1150, 64, 0xffffffffU);  /* SQ2: white in ARGB8888 */
    square(540, 1150, 64, 0xffff0000U);  /* SQ3: red in ARGB8888 */

    for (;;) __asm__ volatile("wfe");
}
