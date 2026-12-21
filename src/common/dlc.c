/* DLC decisions: folder names, the served set, aoc:u and fsp-srv 202. See
   o2n/dlc.h. Runs on game threads: no libc. */

#include "o2n/dlc.h"

#include "o2n/util.h"

bool o2n_dlc_parse_name(const char *name, uint64_t *id)
{
    uint64_t v = 0;
    unsigned n = 0;
    for (; name[n]; n++) {
        char c = name[n];
        unsigned d;
        if (n >= 16) {
            return false;
        }
        if (c >= '0' && c <= '9') {
            d = (unsigned)(c - '0');
        } else if (c >= 'a' && c <= 'f') {
            d = (unsigned)(c - 'a') + 10;
        } else if (c >= 'A' && c <= 'F') {
            d = (unsigned)(c - 'A') + 10;
        } else {
            return false;
        }
        v = (v << 4) | d;
    }
    if (n != 16) {
        return false;
    }
    *id = v;
    return true;
}

void o2n_dlc_sort(uint64_t *ids, uint32_t n)
{
    for (uint32_t i = 1; i < n; i++) {
        uint64_t v = ids[i];
        uint32_t j = i;
        while (j > 0 && ids[j - 1] > v) {
            ids[j] = ids[j - 1];
            j--;
        }
        ids[j] = v;
    }
}

O2nDlcVerdict o2n_dlc_check(const O2nDlcSet *s, uint64_t id)
{
    if (o2n_dlc_index(id) == 0) {
        return O2N_DLC_INDEX_ZERO;
    }
    if (s->count && o2n_dlc_base(id) != s->base) {
        return O2N_DLC_OTHER_BASE;
    }
    if (o2n_dlc_find_data(s, id) >= 0) {
        return O2N_DLC_SAME_INDEX;
    }
    if (s->count >= O2N_DLC_MAX) {
        return O2N_DLC_FULL;
    }
    return O2N_DLC_SERVE;
}

bool o2n_dlc_add(O2nDlcSet *s, uint64_t id, const void *data)
{
    if (o2n_dlc_check(s, id) != O2N_DLC_SERVE) {
        return false;
    }
    uint32_t at = s->count;
    while (at > 0 && s->items[at - 1].id > id) {
        s->items[at] = s->items[at - 1];
        at--;
    }
    s->items[at].id = id;
    s->items[at].data = data;
    s->base = o2n_dlc_base(id);
    s->count++;
    return true;
}

int o2n_dlc_find_data(const O2nDlcSet *s, uint64_t data_id)
{
    uint32_t lo = 0, hi = s ? s->count : 0;
    while (lo < hi) {
        uint32_t mid = lo + (hi - lo) / 2;
        uint64_t id = s->items[mid].id;
        if (id < data_id) {
            lo = mid + 1;
        } else if (id > data_id) {
            hi = mid;
        } else {
            return (int)mid;
        }
    }
    return -1;
}

int o2n_dlc_find_index(const O2nDlcSet *s, int32_t index)
{
    if (!s || !s->count || index <= 0 || (uint64_t)index > O2N_DLC_INDEX_MASK) {
        return -1;
    }
    return o2n_dlc_find_data(s, s->base + (uint64_t)index);
}

/* The index space is 12 bits. A bitmap merges unsorted installed indices
   with served ones in one pass, including duplicates only once. */
static uint32_t walk_indices(const O2nDlcSet *s, const int32_t *sys, uint32_t nsys,
                             uint32_t offset, uint32_t limit, uint8_t *out)
{
    if (!limit) {
        return 0;
    }
    uint32_t bits[(O2N_DLC_INDEX_MASK + 1) / 32];
    o2n_memset(bits, 0, sizeof(bits));
    for (uint32_t i = 0; s && i < s->count; i++) {
        uint32_t v = o2n_dlc_index(s->items[i].id);
        if (v) {
            bits[v / 32] |= 1u << (v % 32);
        }
    }
    for (uint32_t i = 0; sys && i < nsys; i++) {
        int32_t v = sys[i];
        if (v > 0 && (uint32_t)v <= O2N_DLC_INDEX_MASK) {
            bits[(uint32_t)v / 32] |= 1u << ((uint32_t)v % 32);
        }
    }
    uint32_t n = 0;
    for (uint32_t w = 0; w < sizeof(bits) / sizeof(bits[0]); w++) {
        uint32_t word = bits[w];
        while (word) {
            uint32_t bit = (uint32_t)__builtin_ctz(word);
            word &= word - 1;
            if (offset) {
                offset--;
                continue;
            }
            if (out) {
                o2n_wr32(out + 4 * (size_t)n, w * 32 + bit);
            }
            if (++n == limit) {
                return n;
            }
        }
    }
    return n;
}

uint32_t o2n_dlc_count(const O2nDlcSet *s, const int32_t *sys, uint32_t nsys)
{
    if (!sys || !nsys) {
        return s ? s->count : 0;
    }
    return walk_indices(s, sys, nsys, 0, UINT32_MAX, NULL);
}

uint32_t o2n_dlc_list(const O2nDlcSet *s, const int32_t *sys, uint32_t nsys, uint32_t offset,
                      uint32_t count, uint8_t *out, uint32_t cap)
{
    if (!out || !count || !cap) {
        return 0;
    }
    uint32_t limit = count < cap ? count : cap;
    if (!sys || !nsys) {
        if (!s || offset >= s->count) {
            return 0;
        }
        uint32_t n = s->count - offset;
        if (n > limit) {
            n = limit;
        }
        for (uint32_t i = 0; i < n; i++) {
            o2n_wr32(out + 4 * (size_t)i, o2n_dlc_index(s->items[offset + i].id));
        }
        return n;
    }
    return walk_indices(s, sys, nsys, offset, limit, out);
}

int o2n_dlc_aoc(const O2nDlcSet *s, uint32_t cmd, const uint8_t *p, size_t n, O2nAocReq *r)
{
    o2n_memset(r, 0, sizeof(*r));
    r->answer = O2N_AOC_FORWARD;
    if (!s || !s->count) {
        return r->answer;
    }
    switch (cmd) {
    case 2:
        r->answer = O2N_AOC_COUNT;
        break;
    case 3:
        if (p && n >= 8) {
            r->offset = o2n_rd32(p);
            r->count = o2n_rd32(p + 4);
            r->answer = O2N_AOC_LIST;
        }
        break;
    case 5:
        r->answer = O2N_AOC_BASE;
        break;
    case 7:
        if (p && n >= 4) {
            r->index = (int32_t)o2n_rd32(p);
            if (o2n_dlc_find_index(s, r->index) >= 0) {
                r->answer = O2N_AOC_DONE;
            }
        }
        break;
    case 11:
    case 12:
        if (p && n >= 8) {
            r->data_id = o2n_rd64(p);
            if (o2n_dlc_find_data(s, r->data_id) >= 0) {
                r->answer = O2N_AOC_DONE;
            }
        }
        break;
    case 50:
        r->answer = O2N_AOC_DONE;
        break;
    default:
        break;
    }
    return r->answer;
}

int o2n_dlc_data_storage(const O2nDlcSet *s, const uint8_t *p, size_t n, uint64_t *data_id,
                         uint8_t *storage)
{
    if (!p || n < 16) {
        return -1;
    }
    *storage = p[0];
    *data_id = o2n_rd64(p + 8);
    return o2n_dlc_find_data(s, *data_id);
}
