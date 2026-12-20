/* Compare direct and windowed command walks using synthetic records. */
#include "o2n/nvn_cmd.h"
#include <assert.h>
#include <string.h>

typedef struct {
    uint32_t count;
    uint64_t hash;
} Records;

static void record(void *ctx, uint32_t op, const void *payload, uint32_t size)
{
    Records *r = ctx;
    const uint8_t *p = payload;
    r->count++;
    r->hash = r->hash * 31 + op;
    for (uint32_t i = 0; i < size; i++) r->hash = r->hash * 31 + p[i];
}

static uint64_t piece(const void *p, size_t size)
{
    return (O2N_NVN_CTL_PIECE << 62) | ((uint64_t)(size / 8) << 44) |
           (((uintptr_t)p >> 3) & O2N_NVN_CTL_ADDR_MASK);
}

static uint64_t link_to(const void *p)
{
    return (O2N_NVN_CTL_LINK << 62) |
           (((uintptr_t)p >> 3) & O2N_NVN_CTL_ADDR_MASK);
}

static void compare(const uint64_t *control, uint8_t *win, size_t size)
{
    Records a = {0}, b = {0};
    O2nNvnWalk direct, window;
    intptr_t delta = 123;
    o2n_nvn_cmd_walk_inline((uintptr_t)control, record, &a, &direct);
    o2n_nvn_cmd_walk_win_inline((uintptr_t)control, record, &b, win, size, &delta, &window);
    assert(a.count == b.count && a.hash == b.hash && delta == 0);
    assert(direct.records == window.records && direct.pieces == window.pieces);
    assert(direct.links == window.links && direct.bad == window.bad);
    assert(direct.bad_at == window.bad_at);
}

int main(void)
{
    /* Two small records and one larger than several of the windows. */
    _Alignas(8) uint32_t records[] = {1, 16, 11, 12, 2, 8, 3, 40, 21, 22, 23, 24, 25, 26, 27, 28};
    uint64_t second[] = {piece(records + 6, 40), 0};
    uint64_t first[] = {piece(records, 24), link_to(second), 0};
    uint64_t window[16];
    for (size_t n = 0; n <= sizeof(window); n++) compare(first, (uint8_t *)window, n);
    compare(first, (uint8_t *)window + 1, 16);
    records[5] = 7; /* malformed second record */
    compare(first, (uint8_t *)window, sizeof(window));
    return 0;
}
