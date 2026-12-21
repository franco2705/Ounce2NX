/* Portable virtual pool range and copy extent rules. */
#include "o2n/nvn_vmap.h"

#include <string.h>

uint32_t o2n_vmap_check(int64_t voff, uint64_t size, uint64_t vsize, bool has_phys, int64_t poff,
                        uint64_t psize)
{
    if (voff < 0 || !size || (uint64_t)voff > vsize || size > vsize - (uint64_t)voff) {
        return O2N_VMAP_RANGE;
    }
    if (has_phys && (poff < 0 || (uint64_t)poff > psize || size > psize - (uint64_t)poff)) {
        return O2N_VMAP_RANGE;
    }
    if (((uint64_t)voff | size | (has_phys ? (uint64_t)poff : 0)) & (O2N_VMAP_PAGE - 1)) {
        return O2N_VMAP_ALIGN;
    }
    return O2N_VMAP_OK;
}

const char *o2n_vmap_why(uint32_t rc)
{
    switch (rc) {
    case O2N_VMAP_OK:
        return "ok";
    case O2N_VMAP_RANGE:
        return "outside the virtual or the physical pool, or empty";
    case O2N_VMAP_ALIGN:
        return "not whole 64 KiB pages (smaller pages are not mapped on the Switch 1 backend)";
    default:
        return "unknown";
    }
}

bool o2n_vmap_overlaps(const O2nVmapRun *r, uint64_t lo, uint64_t hi)
{
    return lo < hi && r->size && r->voff < hi &&
           (lo <= r->voff || lo - r->voff < r->size);
}

uint32_t o2n_vmap_cut(const O2nVmapRun *r, uint64_t lo, uint64_t hi, O2nVmapRun out[2])
{
    if (!o2n_vmap_overlaps(r, lo, hi)) {
        out[0] = *r;
        return 1;
    }
    uint32_t n = 0;
    if (r->voff < lo) {
        out[n] = *r;
        out[n].size = lo - r->voff;
        n++;
    }
    uint64_t removed = hi - r->voff;
    if (removed < r->size) {
        out[n] = *r;
        out[n].voff = hi;
        out[n].poff = r->poff + removed;
        out[n].size = r->size - removed;
        n++;
    }
    return n;
}

void o2n_vmap_note_kinds(uint8_t *kinds, uint64_t count, uint64_t lo, uint64_t hi, uint8_t kind)
{
    if (!kinds || lo >= hi) {
        return;
    }
    uint64_t first = lo / O2N_VMAP_PAGE;
    uint64_t end = hi / O2N_VMAP_PAGE;
    if (kind) {
        first += lo % O2N_VMAP_PAGE != 0;
    } else {
        end += hi % O2N_VMAP_PAGE != 0;
    }
    if (end > count) {
        end = count;
    }
    if (first < end) {
        memset(kinds + first, kind, (size_t)(end - first));
    }
}

uint32_t o2n_cpuaddr_in_pool(uint64_t a, uint64_t n, uint64_t cpu, uint64_t size, uint64_t *off)
{
    if (!cpu || !size || a < cpu || a - cpu >= size) {
        return O2N_CPUADDR_OUT;
    }
    *off = a - cpu;
    return (n ? n : 1) <= size - *off ? O2N_CPUADDR_IN : O2N_CPUADDR_CROSS;
}

uint64_t o2n_copy_extent(int32_t width, int32_t height, int32_t depth, uint32_t bw, uint32_t bh,
                         uint32_t bpb, int64_t row, int64_t image)
{
    if (width <= 0 || height <= 0 || !bpb || !bw || !bh) {
        return 0;
    }
    uint64_t line = ((uint64_t)width + bw - 1) / bw * bpb;
    uint64_t rows = ((uint64_t)height + bh - 1) / bh;
    uint64_t r = row > 0 ? (uint64_t)row : line;
    uint64_t im, d = depth > 0 ? (uint64_t)depth : 1;
    uint64_t planes, preceding_rows, extent;
    if (image > 0) {
        im = (uint64_t)image;
    } else if (__builtin_mul_overflow(r, rows, &im)) {
        /* An unused image stride need not fit when there is only one image. */
        if (d > 1) return UINT64_MAX;
        im = 0;
    }
    if (__builtin_mul_overflow(d - 1, im, &planes) ||
        __builtin_mul_overflow(rows - 1, r, &preceding_rows) ||
        __builtin_add_overflow(planes, preceding_rows, &extent) ||
        __builtin_add_overflow(extent, line, &extent)) {
        return UINT64_MAX;
    }
    return extent;
}

