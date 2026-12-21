/* Content discovery must interpret title IDs like the game config reader. */
#include "o2n/content.h"
#include "o2n/dump.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static void test_update_names(const char *root, const char *game)
{
    char updates[192], version[224], exefs[256], mainfile[288], err[128];
    O2nDump dump;
    snprintf(updates, sizeof(updates), "%s/updates", game);
    assert(mkdir(updates, 0700) == 0);
    const char *names[] = {"099", "2"};
    for (unsigned i = 0; i < 2; i++) {
        snprintf(version, sizeof(version), "%s/%s", updates, names[i]);
        snprintf(exefs, sizeof(exefs), "%s/exefs", version);
        snprintf(mainfile, sizeof(mainfile), "%s/main", exefs);
        assert(mkdir(version, 0700) == 0 && mkdir(exefs, 0700) == 0);
        FILE *f = fopen(mainfile, "w");
        assert(f);
        fclose(f);
    }
    /* Discovery can report missing NPDM after selecting the version. */
    o2n_dump_discover(game, &dump, err, sizeof(err));
    assert(dump.exefs_version == 2);
    O2nContent content;
    assert(o2n_content_read(root, "test", &content, err, sizeof(err)) == 0);
    assert(content.count == 1 && content.v[0].number == 2);

    for (unsigned i = 0; i < 2; i++) {
        snprintf(version, sizeof(version), "%s/%s", updates, names[i]);
        snprintf(exefs, sizeof(exefs), "%s/exefs", version);
        snprintf(mainfile, sizeof(mainfile), "%s/main", exefs);
        assert(unlink(mainfile) == 0 && rmdir(exefs) == 0 && rmdir(version) == 0);
    }
    assert(rmdir(updates) == 0);
}

static void test_limited_list(const char *games)
{
    const char *dirs[] = {"z", "b", "a"};
    char path[160], names[2][O2N_NAME_MAX];
    for (unsigned i = 0; i < 3; i++) {
        snprintf(path, sizeof(path), "%s/%s", games, dirs[i]);
        assert(mkdir(path, 0700) == 0);
    }
    assert(o2n_dump_list(games, names, 2) == 2);
    assert(strcmp(names[0], "a") == 0 && strcmp(names[1], "b") == 0);
    for (unsigned i = 0; i < 3; i++) {
        snprintf(path, sizeof(path), "%s/%s", games, dirs[i]);
        assert(rmdir(path) == 0);
    }
}

int main(void)
{
    char root[] = "/tmp/o2n-content-XXXXXX";
    char games[128], game[160], ini[192], err[128];
    O2nContent content;
    assert(mkdtemp(root));
    snprintf(games, sizeof(games), "%s/games", root);
    snprintf(game, sizeof(game), "%s/test", games);
    snprintf(ini, sizeof(ini), "%s/game.ini", game);
    assert(mkdir(games, 0700) == 0 && mkdir(game, 0700) == 0);
    FILE *f = fopen(ini, "w");
    assert(f);
    fputs("title_id = 0x1234\ntitle_id = 0x10000000000000000\n", f);
    fclose(f);
    assert(o2n_content_read(root, "test", &content, err, sizeof(err)) == 0);
    assert(content.title_id == 0x1234);
    test_limited_list(games);
    test_update_names(root, game);
    assert(unlink(ini) == 0 && rmdir(game) == 0 && rmdir(games) == 0 && rmdir(root) == 0);
}
