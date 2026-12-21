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

static uint32_t next_random(uint32_t *state)
{
    *state = *state * 1664525u + 1013904223u;
    return *state >> 8;
}

static void test_generated_records(void)
{
    _Alignas(8) uint32_t data[512];
    uint64_t window[16];
    uint32_t state = 0x4e564eu;
    for (unsigned trial = 0; trial < 500; trial++) {
        size_t at = 0, split = 0, bad = 0;
        unsigned count = 2 + next_random(&state) % 30;
        unsigned split_record = 1 + next_random(&state) % (count - 1);
        unsigned bad_record = next_random(&state) % count;
        for (unsigned i = 0; i < count; i++) {
            size_t words = 2 * (1 + next_random(&state) % 8);
            if (i == split_record) split = at;
            if (i == bad_record) bad = at;
            data[at] = next_random(&state);
            data[at + 1] = (uint32_t)(words * sizeof(uint32_t));
            for (size_t j = 2; j < words; j++) data[at + j] = next_random(&state);
            at += words;
        }
        uint64_t second[] = {piece(data + split, (at - split) * 4), 0};
        uint64_t first[] = {piece(data, split * 4), link_to(second), 0};
        for (size_t n = 8; n <= sizeof(window); n += 8) {
            compare(first, (uint8_t *)window, n);
        }
        data[bad + 1] = 7;
        compare(first, (uint8_t *)window, sizeof(window));
    }
}

static unsigned returned_spills;

static void return_spill(void *p)
{
    assert(p);
    returned_spills++;
}

static void test_spill_release(void)
{
    static struct {
        O2nNvnSpill header;
        uint8_t data[O2N_NVN_SPILL_DATA];
    } block;
    uint8_t other[8];
    O2nNvnCmd cmd = {0};
    g_o2n_nvn_spill_free = return_spill;
    g_o2n_nvn_spill_owns = NULL;
    for (unsigned in_block = 0; in_block < 2; in_block++) {
        cmd.magic = O2N_NVN_CMD_MAGIC;
        cmd.spill = &block.header;
        block.header.owner = &cmd;
        block.header.next = NULL;
        cmd.cur = in_block ? block.data + sizeof(block.data) : other;
        cmd.end = cmd.cur;
        cmd.piece = cmd.cur;
        o2n_nvn_cmd_fini(&cmd);
        assert(cmd.magic == O2N_NVN_CMD_DONE && !cmd.spill);
        assert(in_block ? !cmd.cur && !cmd.end && !cmd.piece : cmd.cur == other);
    }
    assert(returned_spills == 2);
    g_o2n_nvn_spill_free = NULL;
}

int main(void)
{
    test_spill_release();
    test_generated_records();
    /* Two small records and one larger than several of the windows. */
    _Alignas(8) uint32_t records[] = {1, 16, 11, 12, 2, 8, 3, 40, 21, 22, 23, 24, 25, 26, 27, 28};
    uint64_t second[] = {piece(records + 6, 40), 0};
    uint64_t first[] = {piece(records, 24), link_to(second), 0};
    uint64_t window[16];
    for (size_t n = 0; n <= sizeof(window); n++) compare(first, (uint8_t *)window, n);
    compare(first, (uint8_t *)window + 1, 16);
    records[5] = 7; /* malformed second record */
    compare(first, (uint8_t *)window, sizeof(window));

    uint64_t cycle[2], flat[3] = {1, 1, 1};
    cycle[0] = piece(records, 16);
    cycle[1] = link_to(&cycle[1]);
    o2n_nvn_cmd_flatten((uintptr_t)cycle, flat, 2);
    assert(flat[0] == cycle[0] && flat[1] == 0);
    assert(o2n_nvn_cmd_pieces((uintptr_t)cycle, 16) == -2);
    compare(&cycle[1], (uint8_t *)window, sizeof(window));
    O2nNvnWalk stopped;
    o2n_nvn_cmd_walk_inline((uintptr_t)&cycle[1], NULL, NULL, &stopped);
    assert(stopped.bad == 3 && stopped.links == 1 && stopped.bad_at == (uintptr_t)&cycle[1]);
    return 0;
}
