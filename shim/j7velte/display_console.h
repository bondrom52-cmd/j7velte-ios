/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef A5XELTE_DISPLAY_CONSOLE_H
#define A5XELTE_DISPLAY_CONSOLE_H

#include <stdint.h>

/* Bounded Exynos7580 display handoff. Diagnostics occupy log[64..95]. */
int a5_display_console_start(volatile uint64_t *log);

/* Bring-up helpers: let a tiny report image reuse the console above. */
void a5_display_text(unsigned row, const char *s);
void a5_display_text_colour(unsigned row, const char *s, uint32_t colour);
void a5_display_flush(void);

/*
 * Report v13: the panel keeps scanning for seconds after hand-off, so the
 * scanout re-arm must happen early - a payload copy can take hundreds of
 * milliseconds, and the console should be alive before it starts.
 */
void a5_display_kick(void);

#endif
