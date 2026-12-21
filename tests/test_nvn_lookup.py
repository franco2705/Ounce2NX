"""Exercise the runtime lookup with the real generated index on the host."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NvnLookupTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "requires a C compiler")
    def test_runtime_lookup(self):
        source = (ROOT / "src/runtime/nvn.c").read_text(encoding="utf-8")
        table = source.split("static const Entry g_entries[] = {", 1)[1].split("};", 1)[0]
        names = []
        for line in table.splitlines():
            match = re.match(r'\s*(?:E\((\w+)\)|EI\("([^"]+)"\)|\{"([^"]+)",)', line)
            if match:
                names.append(next(value for value in match.groups() if value))
        self.assertTrue(names)
        start = source.index('#include "nvn_entry_order.h"')
        end = source.index("\nunsigned o2n_nvn_implemented(", start)
        lookup = source[start:end]
        # Use distinct integer tokens as function addresses. The lookup body
        # and generated index are the ones compiled by the runtime.
        harness = """
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define o2n_strcmp strcmp
typedef struct { const char *name; void *fn; } Entry;
static const Entry g_entries[] = {
"""
        harness += "".join(f"    {{{json.dumps(name)}, (void *)(uintptr_t){i + 1}}},\n"
                           for i, name in enumerate(names))
        harness += """
};
static void *o2n_nvn_state_lookup(const char *name) {
    return strcmp(name, "state-only") == 0 ? (void *)(uintptr_t)9999 : NULL;
}
"""
        harness += lookup
        harness += """
int main(void) {
    if (o2n_nvn_lookup(NULL) || o2n_nvn_lookup("missing")) return 1;
    if (o2n_nvn_lookup("state-only") != (void *)(uintptr_t)9999) return 2;
    for (size_t i = 0; i < sizeof(g_entries) / sizeof(g_entries[0]); i++) {
        if (o2n_nvn_lookup(g_entries[i].name) != g_entries[i].fn) return 3;
    }
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "lookup.c").write_text(harness, encoding="utf-8")
            subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                            "-I", str(ROOT / "src/runtime"), str(path / "lookup.c"),
                            "-o", str(path / "lookup")], check=True)
            subprocess.run([str(path / "lookup")], check=True)


if __name__ == "__main__":
    unittest.main()
