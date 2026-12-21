/* Reset must report filesystem failures without changing the live config. */
#include "o2n/config.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void)
{
    char dir[] = "/tmp/o2n-config-XXXXXX";
    char path[128], child[144];
    O2nConfig cfg, before;
    assert(mkdtemp(dir));
    snprintf(path, sizeof(path), "%s/settings.ini", dir);
    snprintf(child, sizeof(child), "%s/child", path);
    FILE *f = fopen(path, "w");
    assert(f);
    fputs("settings", f);
    fclose(f);
    memset(&cfg, 0x5a, sizeof(cfg));
    memcpy(&before, &cfg, sizeof(cfg));
    assert(!o2n_config_reset(&cfg, NULL, child)); /* parent is a file */
    assert(memcmp(&cfg, &before, sizeof(cfg)) == 0);
    assert(o2n_config_reset(&cfg, NULL, path));
    assert(access(path, F_OK) != 0);
    assert(o2n_config_reset(&cfg, NULL, path)); /* already absent */
    /* Overflow must not be accepted as UINT64_MAX by strtoull. */
    O2nGameInfo gi;
    f = fopen(path, "w");
    assert(f);
    fputs("title_id = 0x10000000000000000\n", f);
    fclose(f);
    assert(!o2n_game_info_load(&gi, path));
    f = fopen(path, "w");
    assert(f);
    fputs("title_id = 0xffffffffffffffff\n", f);
    fclose(f);
    assert(o2n_game_info_load(&gi, path));
    assert(gi.title_id == UINT64_MAX);
    assert(remove(path) == 0);
    assert(rmdir(dir) == 0);
}
