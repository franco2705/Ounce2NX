#include "o2n/nvn_vmap.h"

#include <deko3d.h>

#include "o2n/nvn_abi.h"
#include "o2n/nvn_fmt.h"

/* GPU page kinds (libnx nvidia/types.h NvKind; the same values here so this
   file needs no libnx). */
#define KIND_PITCH 0x00u
#define KIND_Z16 0x01u
#define KIND_S8 0x2au
#define KIND_Z24S8 0x46u
#define KIND_ZF32 0x7bu
#define KIND_ZF32_X24S8 0xc3u
#define KIND_GENERIC_16BX2 0xfeu

/* The newer GPUs' page kinds (NVIDIA's Turing MMU header dev_mmu.h,
   NV_MMU_PTE_KIND_*), as the Switch 2 driver's storage classes carry them. */
#define NKIND_PITCH 0x00u
#define NKIND_Z16 0x01u
#define NKIND_S8 0x02u
#define NKIND_S8Z24 0x03u
#define NKIND_ZF32_X24S8 0x04u
#define NKIND_Z24S8 0x05u
#define NKIND_GENERIC 0x06u
#define NKIND_GENERIC_C 0x08u      /* compressible */
#define NKIND_GENERIC_C_NOPLC 0x09u /* compressible, post-L2 compression off */
#define NKIND_S8_C 0x0au
#define NKIND_Z16_C 0x0bu
#define NKIND_S8Z24_C 0x0cu
#define NKIND_ZF32_X24S8_C 0x0du
#define NKIND_Z24S8_C 0x0eu

static uint32_t dk_image(uint32_t nvn_format)
{
    const O2nNvnFormat *f = o2n_nvn_format(nvn_format);
    return f ? f->image : 0;
}

static bool linear(uint32_t tex_flags, uint32_t target)
{
    return target == NVN_TARGET_BUFFER || (tex_flags & (NVN_TEX_LINEAR | NVN_TEX_LINEAR_RENDER_TARGET));
}

uint32_t o2n_nvn_storage_class(uint32_t nvn_format, uint32_t tex_flags, uint32_t target)
{
    if (linear(tex_flags, target)) {
        return O2N_NVN_CLASS_DEFAULT;
    }
    switch (dk_image(nvn_format)) {
    case DkImageFormat_S8:
        return O2N_NVN_CLASS_DEFAULT | NKIND_S8;
    case DkImageFormat_Z16:
        return O2N_NVN_CLASS_DEFAULT | NKIND_Z16;
    case DkImageFormat_Z24X8:
    case DkImageFormat_Z24S8:
        return O2N_NVN_CLASS_DEFAULT | NKIND_Z24S8;
    case DkImageFormat_ZF32_X24S8:
        return O2N_NVN_CLASS_DEFAULT | NKIND_ZF32_X24S8;
    default: /* colour, and ZF32 (generic memory on the newer GPUs) */
        return O2N_NVN_CLASS_DEFAULT;
    }
}

uint32_t o2n_nvn_raw_storage_class(uint32_t nvn_format, uint32_t tex_flags)
{
    if (tex_flags & (NVN_TEX_LINEAR | NVN_TEX_LINEAR_RENDER_TARGET)) {
        return 1;
    }
    switch (nvn_format) {
    case 0x00: /* none */
        return 0;
    case 0x31: /* STENCIL8 */
    case 0x32: /* DEPTH16 */
        return 3;
    case 0x33: /* DEPTH24 */
    case 0x35: /* DEPTH24_STENCIL8 */
        return 4;
    case 0x36: /* DEPTH32F_STENCIL8 */
        return 5;
    default:
        return 2;
    }
}

uint32_t o2n_vmap_kind(int32_t storage_class, bool *known)
{
    uint32_t c = (uint32_t)storage_class;
    *known = (c & ~0x2ffu) == O2N_NVN_CLASS_DEFAULT;
    if (!*known) {
        return KIND_GENERIC_16BX2;
    }
    switch (c & 0xffu) {
    case NKIND_PITCH: /* the default kind (0x100 alone), or pitch: the same class */
    case NKIND_GENERIC:
    case NKIND_GENERIC_C:
    case NKIND_GENERIC_C_NOPLC:
        return KIND_GENERIC_16BX2;
    case NKIND_Z16:
    case NKIND_Z16_C:
        return KIND_Z16;
    case NKIND_S8:
    case NKIND_S8_C:
        return KIND_S8;
    case NKIND_S8Z24:
    case NKIND_S8Z24_C:
    case NKIND_Z24S8:
    case NKIND_Z24S8_C:
        return KIND_Z24S8; /* deko3d's kind for both 24-bit depth formats */
    case NKIND_ZF32_X24S8:
    case NKIND_ZF32_X24S8_C:
        return KIND_ZF32_X24S8;
    default:
        *known = false;
        return KIND_GENERIC_16BX2;
    }
}

uint32_t o2n_nvn_dk_kind(uint32_t nvn_format, uint32_t tex_flags, uint32_t target)
{
    if (linear(tex_flags, target)) {
        return KIND_PITCH;
    }
    switch (dk_image(nvn_format)) {
    case DkImageFormat_S8:
        return KIND_S8;
    case DkImageFormat_Z16:
        return KIND_Z16;
    case DkImageFormat_Z24X8:
    case DkImageFormat_Z24S8:
        return KIND_Z24S8;
    case DkImageFormat_ZF32:
        return KIND_ZF32;
    case DkImageFormat_ZF32_X24S8:
        return KIND_ZF32_X24S8;
    default:
        return KIND_GENERIC_16BX2;
    }
}
