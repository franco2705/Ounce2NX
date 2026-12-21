/* Content discovery must interpret title IDs like the game config reader. */
#include "o2n/content.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>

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
    assert(unlink(ini) == 0 && rmdir(game) == 0 && rmdir(games) == 0 && rmdir(root) == 0);
}
