/* Compare merged DLC indices with a simple reference set. */
#include "o2n/dlc.h"
#include "o2n/util.h"

#include <assert.h>
#include <string.h>

int main(void)
{
    O2nDlcSet s = {0};
    int32_t sys[256];
    unsigned char present[4096] = {0};
    uint32_t seed = 12345;
    for (unsigned i = 0; i < 32; i++) {
        uint32_t index = i * 127 + 1;
        assert(o2n_dlc_add(&s, 0x10000u + index, NULL));
        present[index] = 1;
    }
    for (unsigned i = 0; i < 32; i++) {
        uint64_t id = 0x10000u + i * 127 + 1;
        assert(o2n_dlc_find_data(&s, id) == (int)i);
        assert(o2n_dlc_find_index(&s, (int32_t)(i * 127 + 1)) == (int)i);
        assert(o2n_dlc_find_data(&s, id - 1) == -1);
    }
    assert(o2n_dlc_find_data(NULL, 0) == -1);
    assert(o2n_dlc_find_data(&s, UINT64_MAX) == -1);
    for (unsigned i = 0; i < 256; i++) {
        seed = seed * 1664525u + 1013904223u;
        sys[i] = (int32_t)((seed >> 12) & 8191) - 2048;
        if (sys[i] > 0 && sys[i] < 4096) present[sys[i]] = 1;
    }
    uint32_t count = 0;
    for (unsigned i = 1; i < 4096; i++) count += present[i];
    assert(o2n_dlc_count(&s, sys, 256) == count);
    assert(o2n_dlc_count(NULL, NULL, 0) == 0);
    assert(o2n_dlc_count(&s, NULL, 0) == s.count);
    for (uint32_t offset = 0; offset <= s.count; offset++) {
        uint8_t out[12] = {0};
        uint32_t n = o2n_dlc_list(&s, NULL, 0, offset, 5, out, 3);
        assert(n == (s.count - offset < 3 ? s.count - offset : 3));
        for (uint32_t i = 0; i < n; i++) {
            assert(o2n_rd32(out + 4 * i) == o2n_dlc_index(s.items[offset + i].id));
        }
    }
    for (uint32_t offset = 0; offset <= count + 1; offset++) {
        uint8_t out[7 * 4];
        memset(out, 0xa5, sizeof(out));
        uint32_t n = o2n_dlc_list(&s, sys, 256, offset, 10, out, 7);
        uint32_t seen = 0, written = 0;
        for (uint32_t i = 1; i < 4096 && written < 7; i++) {
            if (present[i] && seen++ >= offset) {
                assert(written < n && o2n_rd32(out + written * 4) == i);
                written++;
            }
        }
        assert(written == n);
    }
    assert(o2n_dlc_list(&s, sys, 256, 0, 1, NULL, 1) == 0);
}
