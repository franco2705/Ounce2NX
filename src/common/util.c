#include "o2n/util.h"

#include <stdarg.h>
#include <limits.h>

void o2n_memcpy(void *dst, const void *src, size_t n)
{
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    /* 8 bytes a step, aligned or not: the runtime copies only normal memory
       (cached or uncached), where the CPU takes unaligned loads and stores.
       Byte by byte, a copy with a pointer not 8-byte aligned (a record field
       after a 4-byte one, a game's 4-byte array) costs game threads much
       time. Aligned pointers still copy aligned words. */
    while (n >= 32) {
        uint64_t a, b, c, e;
        __builtin_memcpy(&a, s, 8);
        __builtin_memcpy(&b, s + 8, 8);
        __builtin_memcpy(&c, s + 16, 8);
        __builtin_memcpy(&e, s + 24, 8);
        __builtin_memcpy(d, &a, 8);
        __builtin_memcpy(d + 8, &b, 8);
        __builtin_memcpy(d + 16, &c, 8);
        __builtin_memcpy(d + 24, &e, 8);
        d += 32;
        s += 32;
        n -= 32;
    }
    while (n >= 8) {
        uint64_t v;
        __builtin_memcpy(&v, s, 8);
        __builtin_memcpy(d, &v, 8);
        d += 8;
        s += 8;
        n -= 8;
    }
    while (n--) {
        *d++ = *s++;
    }
}

void o2n_memset(void *dst, int value, size_t n)
{
    uint8_t *d = (uint8_t *)dst;
    uint8_t v = (uint8_t)value;
    /* Align once so even an unaligned destination can use word stores. */
    while (n && ((uintptr_t)d & 7)) {
        *d++ = v;
        n--;
    }
    uint64_t word = v * 0x0101010101010101ULL;
    while (n >= 32) {
        /* Fixed-size copies permit writes to objects of any effective type. */
        __builtin_memcpy(d, &word, 8);
        __builtin_memcpy(d + 8, &word, 8);
        __builtin_memcpy(d + 16, &word, 8);
        __builtin_memcpy(d + 24, &word, 8);
        d += 32;
        n -= 32;
    }
    while (n >= 8) {
        __builtin_memcpy(d, &word, 8);
        d += 8;
        n -= 8;
    }
    while (n--) {
        *d++ = v;
    }
}

int o2n_memcmp(const void *a, const void *b, size_t n)
{
    const uint8_t *x = (const uint8_t *)a;
    const uint8_t *y = (const uint8_t *)b;
    /* Compare four words at a time. On a mismatch, fall back to words
       and then bytes in address order for memcmp's ordering. */
    while (n >= 32) {
        uint64_t a0, a1, a2, a3, b0, b1, b2, b3;
        __builtin_memcpy(&a0, x, 8);
        __builtin_memcpy(&a1, x + 8, 8);
        __builtin_memcpy(&a2, x + 16, 8);
        __builtin_memcpy(&a3, x + 24, 8);
        __builtin_memcpy(&b0, y, 8);
        __builtin_memcpy(&b1, y + 8, 8);
        __builtin_memcpy(&b2, y + 16, 8);
        __builtin_memcpy(&b3, y + 24, 8);
        if (((a0 ^ b0) | (a1 ^ b1) | (a2 ^ b2) | (a3 ^ b3)) != 0) {
            break;
        }
        x += 32;
        y += 32;
        n -= 32;
    }
    while (n >= 8) {
        uint64_t u, v;
        __builtin_memcpy(&u, x, sizeof(u));
        __builtin_memcpy(&v, y, sizeof(v));
        if (u != v) {
            break;
        }
        x += 8;
        y += 8;
        n -= 8;
    }
    for (size_t i = 0; i < n; i++) {
        if (x[i] != y[i]) {
            return x[i] < y[i] ? -1 : 1;
        }
    }
    return 0;
}

size_t o2n_strlen(const char *s)
{
    size_t n = 0;
    while (s[n]) {
        n++;
    }
    return n;
}

size_t o2n_strnlen(const char *s, size_t max)
{
    size_t n = 0;
    while (n < max && s[n]) {
        n++;
    }
    return n;
}

int o2n_strcmp(const char *a, const char *b)
{
    while (*a && *a == *b) {
        a++;
        b++;
    }
    return (unsigned char)*a - (unsigned char)*b;
}

int o2n_strncmp(const char *a, const char *b, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        if (a[i] != b[i] || !a[i]) {
            return (unsigned char)a[i] - (unsigned char)b[i];
        }
    }
    return 0;
}

size_t o2n_strlcpy(char *dst, const char *src, size_t dstsz)
{
    size_t len = o2n_strlen(src);
    if (dstsz) {
        size_t n = len < dstsz - 1 ? len : dstsz - 1;
        o2n_memcpy(dst, src, n);
        dst[n] = 0;
    }
    return len;
}

size_t o2n_strlcat(char *dst, const char *src, size_t dstsz)
{
    size_t used = o2n_strnlen(dst, dstsz);
    if (used == dstsz) {
        return used + o2n_strlen(src);
    }
    return used + o2n_strlcpy(dst + used, src, dstsz - used);
}

bool o2n_path_join(char *dst, size_t dstsz, const char *dir, const char *name)
{
    size_t dl = o2n_strlen(dir);
    while (dl > 1 && dir[dl - 1] == '/') {
        dl--;
    }
    while (*name == '/') {
        name++;
    }
    size_t nl = o2n_strlen(name);
    if (dl + 1 + nl + 1 > dstsz) {
        return false;
    }
    o2n_memcpy(dst, dir, dl);
    dst[dl] = '/';
    o2n_memcpy(dst + dl + 1, name, nl);
    dst[dl + 1 + nl] = 0;
    return true;
}

/* --- formatter ----------------------------------------------------------- */

typedef struct {
    char *dst;
    size_t cap;
    size_t len;
} Out;

static void out_ch(Out *o, char c)
{
    if (o->len + 1 < o->cap) {
        o->dst[o->len] = c;
    }
    o->len++;
}

static void out_pad(Out *o, char c, int n)
{
    if (n <= 0) {
        return;
    }
    /* Count discarded padding without iterating over it. */
    size_t room = o->cap > o->len ? o->cap - o->len - 1 : 0;
    size_t written = (size_t)n < room ? (size_t)n : room;
    for (size_t i = 0; i < written; i++) {
        o->dst[o->len + i] = c;
    }
    o->len += (size_t)n;
}

static int decimal_digit(int value, char digit)
{
    int d = digit - '0';
    return value > (INT_MAX - d) / 10 ? INT_MAX : value * 10 + d;
}

static void out_str(Out *o, const char *s, int maxlen, int width, bool left)
{
    if (!s) {
        s = "(null)";
    }
    int n = 0;
    while ((maxlen < 0 || n < maxlen) && s[n]) {
        n++;
    }
    if (!left) {
        out_pad(o, ' ', width - n);
    }
    for (int i = 0; i < n; i++) {
        out_ch(o, s[i]);
    }
    if (left) {
        out_pad(o, ' ', width - n);
    }
}

/* sign: '-', '+' or 0 (none). */
static void out_num(Out *o, uint64_t v, char sign, unsigned base, bool upper, int width,
                    bool zero, bool left)
{
    char buf[24];
    int n = 0;
    const char *digits = upper ? "0123456789ABCDEF" : "0123456789abcdef";
    do {
        buf[n++] = digits[v % base];
        v /= base;
    } while (v);
    int total = n + (sign ? 1 : 0);
    if (!left && !zero) {
        out_pad(o, ' ', width - total);
    }
    if (sign) {
        out_ch(o, sign);
    }
    if (!left && zero) {
        out_pad(o, '0', width - total);
    }
    while (n) {
        out_ch(o, buf[--n]);
    }
    if (left) {
        out_pad(o, ' ', width - total);
    }
}

int o2n_vsnprintf(char *dst, size_t dstsz, const char *fmt, __builtin_va_list ap)
{
    Out o = {dst, dstsz, 0};
    for (; *fmt; fmt++) {
        if (*fmt != '%') {
            out_ch(&o, *fmt);
            continue;
        }
        fmt++;
        bool left = false;
        bool zero = false;
        bool plus = false;
        for (;; fmt++) {
            if (*fmt == '-') {
                left = true;
            } else if (*fmt == '+') {
                plus = true;
            } else if (*fmt == '0') {
                zero = true;
            } else {
                break;
            }
        }
        int width = 0;
        if (*fmt == '*') {
            width = va_arg(ap, int);
            if (width < 0) {
                left = true;
                width = width == INT_MIN ? INT_MAX : -width;
            }
            fmt++;
        } else {
            while (*fmt >= '0' && *fmt <= '9') {
                width = decimal_digit(width, *fmt++);
            }
        }
        int prec = -1;
        if (*fmt == '.') {
            fmt++;
            if (*fmt == '*') {
                prec = va_arg(ap, int);
                fmt++;
            } else {
                prec = 0;
                while (*fmt >= '0' && *fmt <= '9') {
                    prec = decimal_digit(prec, *fmt++);
                }
            }
        }
        int lng = 0;
        while (*fmt == 'l') {
            lng++;
            fmt++;
        }
        bool size_mod = *fmt == 'z';
        if (size_mod) {
            fmt++;
        }
        switch (*fmt) {
        case 's':
            out_str(&o, va_arg(ap, const char *), prec, width, left);
            break;
        case 'c':
            out_ch(&o, (char)va_arg(ap, int));
            break;
        case 'd':
        case 'i': {
            int64_t v = size_mod ? va_arg(ap, ptrdiff_t)
                        : lng >= 2 ? va_arg(ap, long long)
                        : lng == 1 ? va_arg(ap, long)
                                   : va_arg(ap, int);
            uint64_t mag = v < 0 ? (uint64_t)0 - (uint64_t)v : (uint64_t)v;
            out_num(&o, mag, v < 0 ? '-' : plus ? '+' : 0, 10, false, width, zero, left);
            break;
        }
        case 'u':
            out_num(&o, size_mod ? va_arg(ap, size_t)
                        : lng >= 2 ? va_arg(ap, unsigned long long)
                        : lng == 1 ? va_arg(ap, unsigned long)
                                   : va_arg(ap, unsigned),
                    0, 10, false, width, zero, left);
            break;
        case 'x':
        case 'X':
            out_num(&o, size_mod ? va_arg(ap, size_t)
                        : lng >= 2 ? va_arg(ap, unsigned long long)
                        : lng == 1 ? va_arg(ap, unsigned long)
                                   : va_arg(ap, unsigned), 0, 16,
                    *fmt == 'X', width, zero, left);
            break;
        case 'p':
            out_ch(&o, '0');
            out_ch(&o, 'x');
            out_num(&o, (uint64_t)(uintptr_t)va_arg(ap, void *), 0, 16, false, width, zero,
                    left);
            break;
        case '%':
            out_ch(&o, '%');
            break;
        case 0:
            fmt--;
            break;
        default:
            out_ch(&o, '%');
            out_ch(&o, *fmt);
            break;
        }
    }
    if (dstsz) {
        dst[o.len < dstsz ? o.len : dstsz - 1] = 0;
    }
    return o.len > INT_MAX ? INT_MAX : (int)o.len;
}

int o2n_snprintf(char *dst, size_t dstsz, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int n = o2n_vsnprintf(dst, dstsz, fmt, ap);
    va_end(ap);
    return n;
}

#include "o2n/spin.h"

#ifdef __SWITCH__
#include <switch/types.h>
#include <switch/kernel/svc.h>

void o2n_spin_yield(void)
{
    svcSleepThread(-2); /* yield to any thread, including lower priority ones */
}
#else
void o2n_spin_yield(void)
{
}
#endif
