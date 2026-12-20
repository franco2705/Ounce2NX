#!/usr/bin/env python3
"""Compile and exercise the actual NVN watched-range overlap helper on the host."""
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
source = (ROOT / "src/runtime/nvn.c").read_text()
match = re.search(
    r"static bool pkg_ranges_overlap\\(uint64_t a, uint64_t a_size, uint64_t b, uint64_t b_size\\)\\s*\\{",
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
program = """#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
""" + helper + """
int main(void) {
    const uint64_t values[] = {0, 1, 2, 3, 15, 16, UINT64_MAX-1, UINT64_MAX};
    unsigned long count = 0;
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
        ++count;
    }
    printf("NVN overlap boundary cases: %lu passed\\n", count);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp)
    (path / "test.c").write_text(program)
    subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(path / "test.c"), "-o", str(path / "test")], check=True)
    subprocess.run([str(path / "test")], check=True)
