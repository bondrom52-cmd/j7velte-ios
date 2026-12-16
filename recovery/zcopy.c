/* zcopy FILE OFFSET LENGTH: copy LENGTH bytes at OFFSET of FILE to stdout.
 * aarch64 Linux, no libc: raw syscalls only, statically linked. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef unsigned long u64;

static long
sys3(long n, long a, long b, long c)
{
	register long x8 asm("x8") = n;
	register long x0 asm("x0") = a;
	register long x1 asm("x1") = b;
	register long x2 asm("x2") = c;
	asm volatile ("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2) : "memory");
	return x0;
}

#define SYS_CLOSE 57
#define SYS_LSEEK 62
#define SYS_READ 63
#define SYS_WRITE 64
#define SYS_OPENAT 56
#define SYS_EXIT 93
#define AT_FDCWD (-100)
#define O_RDONLY 0
#define EINTR (-4)

void *memset(void *p, int v, unsigned long n) { u8 *d = (u8 *)p; while (n--) *d++ = (u8)v; return p; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *a = (u8 *)d; const u8 *b = (const u8 *)s; while (n--) *a++ = *b++; return d; }

static void
err(const char *s)
{
	long n = 0;
	while (s[n]) n++;
	sys3(SYS_WRITE, 2, (long)s, n);
}

static void
die(const char *s)
{
	err(s);
	sys3(SYS_EXIT, 1, 0, 0);
	for (;;) {}
}

static u64
parse_u64(const char *s)
{
	u64 v = 0;
	while (*s >= '0' && *s <= '9') {
		v = v * 10 + (u64)(*s - '0');
		s++;
	}
	return v;
}

static u8 buf[1 << 20];

void
zmain(u64 *sp)
{
	u64 argc = sp[0];
	char **argv = (char **)&sp[1];
	long fd, r;
	u64 off, len;

	if (argc < 4) {
		err("usage: zcopy FILE OFFSET LENGTH\n");
		sys3(SYS_EXIT, 2, 0, 0);
		for (;;) {}
	}
	off = parse_u64(argv[2]);
	len = parse_u64(argv[3]);
	fd = sys3(SYS_OPENAT, AT_FDCWD, (long)argv[1], O_RDONLY);
	if (fd < 0) die("zcopy: open failed\n");
	r = sys3(SYS_LSEEK, fd, (long)off, 0);
	if (r < 0) die("zcopy: seek failed\n");
	while (len > 0) {
		u32 want = len > sizeof(buf) ? (u32)sizeof(buf) : (u32)len;
		long n, done;
		for (;;) {
			n = sys3(SYS_READ, fd, (long)buf, want);
			if (n == EINTR) continue;
			break;
		}
		if (n == 0) die("zcopy: unexpected EOF\n");
		if (n < 0) die("zcopy: read failed\n");
		done = 0;
		while (done < n) {
			long w = sys3(SYS_WRITE, 1, (long)(buf + done), n - done);
			if (w == EINTR) continue;
			if (w <= 0) die("zcopy: write failed\n");
			done += w;
		}
		len -= (u64)n;
	}
	sys3(SYS_CLOSE, fd, 0, 0);
	sys3(SYS_EXIT, 0, 0, 0);
}

__attribute__((naked)) void
_start(void)
{
	asm volatile ("mov x0, sp\n\tb zmain\n");
}
