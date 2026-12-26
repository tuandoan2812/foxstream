// Real Direct control extraction over synthetic nodes; no game data or keys.
#include "../../peanuts/import/nx_direct.c"
#include <assert.h>
#include <stdarg.h>

_Atomic int nx_stop;
static NxNode root;
void nx_err(const char *fmt, ...) { (void)fmt; }
int nx_title_control(const NxTitle *t, NxNca *n) { (void)t; memset(n, 0, sizeof *n); return 0; }
int nx_nca_find_section(const NxNca *n, int type) { (void)n; (void)type; return 0; }
NxNode *nx_romfs_tree(NxNca *n, int sec) { (void)n; (void)sec; return &root; }
void nx_node_free(NxNode *n) { (void)n; }
void nx_nca_close(NxNca *n) { (void)n; }
int nx_node_read(const NxNode *f, uint64_t off, void *buf, size_t len) {
    assert(off <= f->size && len <= f->size - off);
    memset(buf, (int)f->off, len); return 0;
}
static void check_file(const char *dir, const char *name, size_t size, int byte) {
    char path[1600]; snprintf(path, sizeof path, "%s/control/%s", dir, name);
    FILE *f = fopen(path, "rb"); assert(f);
    for (size_t i = 0; i < size; i++) assert(fgetc(f) == byte);
    assert(fgetc(f) == EOF); fclose(f);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    NxNode nacp = {.name = "control.nacp", .size = 0x4000, .off = 42};
    NxNode en = {.name = "icon_AmericanEnglish.dat", .size = 40, .off = 0xff};
    NxNode ja = {.name = "icon_Japanese.dat", .size = 24, .off = 0xd8};
    NxNode junk = {.name = "unrelated.bin", .size = 30};
    NxNode escape = {.name = "icon_../../escape.dat", .size = 30};
    NxNode big = {.name = "icon_TooBig.dat", .size = (1u << 20) + 1};
    NxNode empty = {.name = "icon_Empty.dat"};
    NxNode *kids[] = {&nacp, &en, &ja, &junk, &escape, &big, &empty};
    root.kids = kids; root.nkids = sizeof kids / sizeof kids[0];
    NxTitle title = {0}; strcpy(title.control, "fixture");
    extract_control_nacp(&title, argv[1]);
    check_file(argv[1], "control.nacp", nacp.size, 42);
    check_file(argv[1], en.name, en.size, 0xff);
    check_file(argv[1], ja.name, ja.size, 0xd8);
    char path[1600]; snprintf(path, sizeof path, "%s/control", argv[1]);
    DIR *d = opendir(path); assert(d); int files = 0; struct dirent *e;
    while ((e = readdir(d))) if (strcmp(e->d_name, ".") && strcmp(e->d_name, "..")) files++;
    closedir(d); assert(files == 3);
    puts("Direct control: NACP, both icon languages, filtering and size limits: PASS");
    return 0;
}
