// Run once per case: accepted/rejected config, then immutable selection and catalog priority.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "game_profile.h"
extern int nxhost_select(const char *, int);
extern int nxhost_select_runtime(const char *, int, const char *);

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return 3;
    char text[20000] = {0};
    size_t n = fread(text, 1, sizeof text - 1, f);
    fclose(f);
    text[n] = 0;
    int want = atoi(argv[3]);
    int ok = nxhost_select_runtime(argv[1], 0, text);
    if (ok != want) return 4;
    if (!ok) { if (dm_selected) return 5; puts("rejected without publication"); return 0; }
    if (strcmp(DM_GAME_ID, argv[1]) || strcmp(dm_selected->title, argv[1])) return 6;
    if (!nxhost_select(argv[1], 0) || nxhost_select(argv[1], 1)) return 7;
    if (nxhost_select("0400341027E14000", 0)) return 8;
    if (DM_GAME_NMOD < 1 || DM_GAME_NMOD > 16) return 9;
    puts("selected and frozen");
    return 0;
}
