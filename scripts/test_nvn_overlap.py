#!/usr/bin/env python3
"""Compile and exercise the actual NVN watched-range overlap helper on the host."""
import os
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
source = (ROOT / "src/runtime/nvn.c").read_text()
match = re.search(
    r"static bool pkg_ranges_overlap\(uint64_t a, uint64_t a_size, uint64_t b, uint64_t b_size\)\s*\{",
    source,
)
if not match:
    raise SystemExit("NVN overlap helper not found; update this test when refactoring")
start = match.start()
depth = 1
end = match.end()
while depth and end < len(source):
    if source[end] == "{":
        depth += 1
    elif source[end] == "}":
        depth -= 1
    end += 1
if depth:
    raise SystemExit("NVN overlap helper has unbalanced braces")
helper = source[start:end]
# Ensure the tested helper remains connected to both production call sites.
for function_name in ("pkg_flush", "pkg_copy"):
    callsite = re.search(
        rf"static void {function_name}\([^)]*\)\s*\{{",
        source,
    )
    if not callsite:
        raise SystemExit(f"NVN production call site missing: {function_name}")
    body_start = callsite.end()
    depth = 1
    pos = body_start
    while depth and pos < len(source):
        if source[pos] == "{":
            depth += 1
        elif source[pos] == "}":
            depth -= 1
        pos += 1
    if depth or "pkg_ranges_overlap(" not in source[body_start:pos]:
        raise SystemExit(f"NVN overlap helper not used by {function_name}")

# Zero-length watched writes should return before walking tracked entries.
for function_name in ("pkg_flush", "pkg_copy"):
    callsite = re.search(rf"static void {function_name}\([^)]*\)\s*\{{", source)
    if not callsite:
        raise SystemExit(f"missing watched-write function: {function_name}")
    body = source[callsite.end():]
    if function_name == "pkg_flush":
        if "if (!p || !n || off < 0 ||" not in body.split("uint32_t cnt = pkg_count();", 1)[0]:
            raise SystemExit("pkg_flush must skip zero-length writes")
    else:
        if "if (!n)" not in body.split("uint32_t cnt = pkg_count();", 1)[0]:
            raise SystemExit("pkg_copy must skip zero-length writes")

program = """#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
""" + helper + """
int main(void) {
    const uint64_t values[] = {0, 1, 2, 3, 15, 16, UINT64_MAX-1, UINT64_MAX};
    unsigned long count = 0;
    unsigned long overlaps = 0, disjoint = 0, empty = 0;
    for (unsigned a=0; a<8; ++a)
    for (unsigned n=0; n<8; ++n)
    for (unsigned b=0; b<8; ++b)
    for (unsigned m=0; m<8; ++m) {
        uint64_t x=values[a], xn=values[n], y=values[b], yn=values[m];
        /* Independent 128-bit interval oracle: no 64-bit wraparound. */
        bool expected = xn && yn &&
            (__uint128_t)x < (__uint128_t)y + yn &&
            (__uint128_t)y < (__uint128_t)x + xn;
        if (pkg_ranges_overlap(x,xn,y,yn) != expected) {
            fprintf(stderr, "range mismatch at %u,%u,%u,%u\\n",a,n,b,m);
            return 1;
        }
        if (!xn || !yn) ++empty;
        else if (expected) ++overlaps;
        else ++disjoint;
        ++count;
    }
    /* Deterministic xorshift64*: exercise broad 64-bit inputs without
       nondeterministic CI failures or a dependency on libc rand(). */
    uint64_t seed = UINT64_C(0x9e3779b97f4a7c15);
    for (unsigned i=0; i<100000; ++i) {
        uint64_t v[4];
        for (unsigned j=0; j<4; ++j) {
            seed ^= seed >> 12;
            seed ^= seed << 25;
            seed ^= seed >> 27;
            v[j] = seed * UINT64_C(2685821657736338717);
        }
        bool expected = v[1] && v[3] &&
            (__uint128_t)v[0] < (__uint128_t)v[2] + v[3] &&
            (__uint128_t)v[2] < (__uint128_t)v[0] + v[1];
        if (pkg_ranges_overlap(v[0],v[1],v[2],v[3]) != expected) {
            fprintf(stderr, "random range mismatch at %u\\n", i);
            return 1;
        }
        if (!v[1] || !v[3]) ++empty;
        else if (expected) ++overlaps;
        else ++disjoint;
        ++count;
    }
    /* Targeted positive and negative cases: uniformly random 64-bit
       intervals almost never overlap, so exercise nearby starts explicitly. */
    for (unsigned i=0; i<100000; ++i) {
        seed ^= seed >> 12;
        seed ^= seed << 25;
        seed ^= seed >> 27;
        uint64_t a = seed * UINT64_C(2685821657736338717);
        uint64_t b = a + (uint64_t)(i % 65) - 32;
        uint64_t an = (uint64_t)(i % 97);
        uint64_t bn = (uint64_t)((i * 7u) % 97);
        bool expected = an && bn &&
            (__uint128_t)a < (__uint128_t)b + bn &&
            (__uint128_t)b < (__uint128_t)a + an;
        if (pkg_ranges_overlap(a,an,b,bn) != expected) {
            fprintf(stderr, "nearby range mismatch at %u\\n", i);
            return 1;
        }
        if (!an || !bn) ++empty;
        else if (expected) ++overlaps;
        else ++disjoint;
        ++count;
    }
    if (!overlaps || !disjoint || !empty) {
        fprintf(stderr, "insufficient overlap coverage: %lu/%lu/%lu\\n",
                overlaps, disjoint, empty);
        return 1;
    }
    printf("NVN overlap range cases: %lu passed (overlap=%lu disjoint=%lu empty=%lu)\\n",
           count, overlaps, disjoint, empty);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp)
    (path / "test.c").write_text(program)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    str(path / "test.c"), "-o", str(path / "test")], check=True)
    subprocess.run([str(path / "test")], check=True)

# Compile the production texture signature helper separately. A partial
# final word must affect the signature, including 1-byte textures.
sig_match = re.search(r"static uint64_t pkg_sig\(const uint8_t \*p, uint64_t n\)\s*\{", source)
if not sig_match:
    raise SystemExit("NVN texture signature helper missing")
pos = sig_match.end()
depth = 1
while depth and pos < len(source):
    if source[pos] == "{":
        depth += 1
    elif source[pos] == "}":
        depth -= 1
    pos += 1
if depth:
    raise SystemExit("NVN texture signature helper has unbalanced braces")
sig_helper = source[sig_match.start():pos]
sig_program = """#include <stdint.h>
#define PKG_SAMPLE 4096
""" + sig_helper + """
int main(void) {
    uint64_t aligned[520] = {0};
    uint8_t *p = (uint8_t *)aligned;
    if (pkg_sig(p, 1) != 0 || pkg_sig(p, 15) != 0) return 1;
    for (unsigned n = 1; n < 16; ++n) {
        p[n - 1] = 1;
        if (!pkg_sig(p, n)) return 2;
        p[n - 1] = 0;
    }
    p[7] = 1;
    if (pkg_sig(p, 8) == 0 || pkg_sig(p, 7) != 0) return 3;
    p[7] = 0;
    p[8] = 1;
    if (pkg_sig(p, 9) == 0 || pkg_sig(p, 8) != 0) return 4;
    p[8] = 0;
    /* Identical byte sequences at aligned and unaligned addresses must
       produce the same signature without triggering alignment UBSan. */
    for (unsigned n = 1; n <= 14; ++n) {
        for (unsigned j = 0; j < n; ++j) {
            p[j] = (uint8_t)(j * 17 + 1);
            p[17 + j] = p[j];
        }
        if (pkg_sig(p, n) != pkg_sig(p + 17, n)) return 5;
    }
    /* Reset bytes written by earlier cases before checking an empty prefix. */
    for (unsigned j = 0; j < 40; ++j) p[j] = 0;
    /* The sampled prefix is capped at PKG_SAMPLE, including partial tails. */
    p[4095] = 1;
    if (!pkg_sig(p, 4096) || !pkg_sig(p, 4097)) return 6;
    p[4095] = 0;
    if (pkg_sig(p, 4096) || pkg_sig(p, 4097)) return 7;
    p[4096] = 1;
    if (pkg_sig(p, 4097)) return 8;
    p[4096] = 0;
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp)
    (path / "signature.c").write_text(sig_program)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall",
                    "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", str(path / "signature.c"),
                    "-o", str(path / "signature")], check=True)
    subprocess.run([str(path / "signature")], check=True)

# Both raw texture call sites must use the same overflow-safe sample placement.
raw_source = source[source.index("static uint64_t raw_sample_offset("):]
for fn in ("static uint64_t raw_sig(", "static bool raw_sig_mapped("):
    start = raw_source.index(fn)
    end = raw_source.find(chr(10) + "static ", start + len(fn))
    body = raw_source[start:end if end >= 0 else None]
    if "raw_sample_offset(span, i)" not in body:
        raise SystemExit(f"{fn} does not use shared sample offsets")

# Execute the production sample-offset helper at extreme 64-bit sizes.
sample_start = source.index("static uint64_t raw_sample_offset(")
sample_body = source.index("{", sample_start)
sample_end = sample_body + 1
sample_depth = 1
while sample_depth and sample_end < len(source):
    if source[sample_end] == "{":
        sample_depth += 1
    elif source[sample_end] == "}":
        sample_depth -= 1
    sample_end += 1
if sample_depth:
    raise SystemExit("unterminated raw sample offset helper")
sample_helper = source[sample_start:sample_end]
sample_program = """#include <stdint.h>
#include <limits.h>
#define RAW_SIG_SAMPLES 16u
""" + sample_helper + """
int main(void) {
    const uint64_t spans[] = {0, 1, 127, 128, 4096, UINT64_MAX - 512, UINT64_MAX};
    for (unsigned k = 0; k < sizeof(spans) / sizeof(spans[0]); ++k) {
        uint64_t prev = 0;
        for (uint64_t i = 0; i < RAW_SIG_SAMPLES; ++i) {
            uint64_t v = raw_sample_offset(spans[k], i);
            if (v > spans[k] || (i && v < prev) || (v & 127)) return 1;
            prev = v;
        }
        if (raw_sample_offset(spans[k], RAW_SIG_SAMPLES - 1) !=
            (spans[k] & ~UINT64_C(127))) return 2;
    }
    /* Compare against 128-bit reference arithmetic to catch overflow and
       rounding mistakes across the full 64-bit input domain. */
    uint64_t seed = UINT64_C(0xC0FFEE123456789A);
    for (unsigned k = 0; k < 20000; ++k) {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        uint64_t span = seed;
        for (uint64_t i = 0; i < RAW_SIG_SAMPLES; ++i) {
            uint64_t expected = (uint64_t)(((__uint128_t)span * i) /
                                          (RAW_SIG_SAMPLES - 1)) & ~UINT64_C(127);
            if (raw_sample_offset(span, i) != expected) return 3;
        }
    }
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp)
    (path / "sample.c").write_text(sample_program)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall",
                    "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", str(path / "sample.c"),
                    "-o", str(path / "sample")], check=True)
    subprocess.run([str(path / "sample")], check=True)

# Raw probe validation must precede pointer arithmetic and check both words.
holds_start = source.index("static bool raw_holds(")
holds_end = source.index("/* The first slot of an address", holds_start)
holds_body = source[holds_start:holds_end]
guard = holds_body.find("if (n < 36 || off > n - 36)")
pointer = holds_body.find("const uint8_t *w = p + off;")
if guard < 0 or pointer < 0 or guard > pointer:
    raise SystemExit("raw_holds must validate probe bounds before pointer arithmetic")
if "!page_mapped(w) || !page_mapped(w + 32)" not in holds_body:
    raise SystemExit("raw_holds must validate both probe endpoints")

# A raw probe may straddle a page boundary even when its base is mapped.
probe_start = source.index("static bool raw_probe(")
probe_end = source.index("/* The mark of n bytes", probe_start)
probe_body = source[probe_start:probe_end]
if "from > n || n - from < 128" not in probe_body:
    raise SystemExit("raw_probe must reject undersized ranges without overflow")
if "!page_mapped(p + i + 32) || !page_mapped(p + i + 95)" not in probe_body:
    raise SystemExit("raw_probe must check both ends of its 64-byte read window")

# Compile and execute the actual raw_probe implementation with a controllable
# mapped-page predicate. This exercises its early-return and read paths.
probe_open = source.index("{", probe_start)
probe_close = probe_open + 1
probe_depth = 1
while probe_depth and probe_close < len(source):
    if source[probe_close] == "{":
        probe_depth += 1
    elif source[probe_close] == "}":
        probe_depth -= 1
    probe_close += 1
if probe_depth:
    raise SystemExit("unterminated raw_probe implementation")
probe_helper = source[probe_start:probe_close]
probe_program = """#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#define RAW_NO_PROBE UINT32_MAX
static bool allow_mapped = true;
static const void *blocked_address = NULL;
static bool page_mapped(const void *p) {
    return allow_mapped && p != blocked_address;
}
""" + probe_helper + """
int main(void) {
    uint32_t storage[128] = {0};
    const uint8_t *p = (const uint8_t *)storage;
    uint32_t at = RAW_NO_PROBE, a = 0, b = 0;
    if (raw_probe(p, 0, 0, &at, &a, &b)) return 1;
    if (raw_probe(p, 127, 0, &at, &a, &b)) return 2;
    if (raw_probe(p, 128, 129, &at, &a, &b)) return 3;
    if (raw_probe(p, 128, 0, &at, &a, &b)) return 4;
    storage[8] = 7;
    storage[16] = 9;
    allow_mapped = false;
    if (raw_probe(p, 128, 0, &at, &a, &b)) return 5;
    allow_mapped = true;
    if (!raw_probe(p, 128, 0, &at, &a, &b)) return 6;
    if (at != 8 || a != 7 || b != 9) return 7;
    /* A mapped first word does not imply that the final probe word is mapped. */
    blocked_address = p + 95;
    if (raw_probe(p, 128, 0, &at, &a, &b)) return 8;
    blocked_address = p + 32;
    if (raw_probe(p, 128, 0, &at, &a, &b)) return 9;
    blocked_address = NULL;
    if (!raw_probe(p, 128, 0, &at, &a, &b)) return 10;
    /* A second 128-byte unit is independently searchable. */
    storage[8] = storage[16] = 0;
    storage[32 + 8] = 11;
    storage[32 + 16] = 13;
    if (!raw_probe(p, 256, 0, &at, &a, &b)) return 11;
    if (at != 40 || a != 11 || b != 13) return 12;
    if (!raw_probe(p, 256, 128, &at, &a, &b)) return 13;
    if (at != 40 || a != 11 || b != 13) return 14;
    if (raw_probe(p, 255, 128, &at, &a, &b)) return 15;
    /* Huge lengths must not wrap the loop's induction variable. Start
       beyond the representable final increment, with no memory reads. */
    if (raw_probe(p, UINT64_MAX, UINT64_MAX - 127, &at, &a, &b)) return 16;
    if (raw_probe(p, UINT64_MAX, UINT64_MAX, &at, &a, &b)) return 17;
    /* A skipped unmapped block must not suppress a later valid probe. */
    blocked_address = p + 32;
    if (!raw_probe(p, 256, 0, &at, &a, &b)) return 18;
    if (at != 40 || a != 11 || b != 13) return 19;
    blocked_address = p + 95;
    if (!raw_probe(p, 256, 0, &at, &a, &b)) return 20;
    if (at != 40 || a != 11 || b != 13) return 21;
    /* Reject unrepresentable probe word indices without touching memory. */
    if (raw_probe(p, UINT64_MAX, UINT64_C(0x400000000), &at, &a, &b)) return 22;
    /* A zero-valued word against a nonzero word is still a valid probe. */
    storage[32 + 8] = 0;
    if (!raw_probe(p, 256, 128, &at, &a, &b)) return 23;
    if (at != 40 || a != 0 || b != 13) return 24;
    storage[32 + 8] = 11;
    storage[32 + 16] = 0;
    if (!raw_probe(p, 256, 128, &at, &a, &b)) return 25;
    if (at != 40 || a != 11 || b != 0) return 26;
    /* The final word pair of a 128-byte unit must also be discoverable. */
    storage[32 + 8] = storage[32 + 16] = 0;
    storage[32 + 8 + 7] = 0x12345678u;
    storage[32 + 16 + 7] = 0x87654321u;
    if (!raw_probe(p, 256, 128, &at, &a, &b)) return 27;
    if (at != 47 || a != 0x12345678u || b != 0x87654321u) return 28;
    if (raw_probe(p, 255, 128, &at, &a, &b)) return 29;
    /* The first differing pair, not a later pair, determines the mark. */
    storage[32 + 8 + 2] = 0xAAu;
    storage[32 + 16 + 2] = 0xBBu;
    if (!raw_probe(p, 256, 128, &at, &a, &b)) return 30;
    if (at != 42 || a != 0xAAu || b != 0xBBu) return 31;
    /* Equal words in earlier positions must not mask a later difference. */
    storage[32 + 8 + 2] = storage[32 + 16 + 2] = 0xCCu;
    if (!raw_probe(p, 256, 128, &at, &a, &b)) return 32;
    if (at != 47 || a != 0x12345678u || b != 0x87654321u) return 33;
    /* Even with a huge advertised span, a starting offset beyond the
       representable probe-index range must return without dereferencing. */
    if (raw_probe(p, UINT64_MAX, UINT64_C(0x3ffffffe0), &at, &a, &b)) return 34;
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp)
    (path / "probe.c").write_text(probe_program)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall",
                    "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", str(path / "probe.c"),
                    "-o", str(path / "probe")], check=True)
    subprocess.run([str(path / "probe")], check=True)

# The probe loop must never wrap its uint64_t induction variable.
if "last > UINT64_MAX - 128" not in probe_body or "i <= last; i += 128" not in probe_body:
    # Re-read the current production source slice rather than relying on
    # stale local edits to the extracted function.
    probe_body = source[probe_start:probe_end]
    if "last > UINT64_MAX - 128" not in probe_body or "i <= last; i += 128" not in probe_body:
        raise SystemExit("raw_probe loop must cap its last increment")
