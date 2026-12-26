// Exercise the real host ReadFile dispatch without game data or importer keys.
// A Direct NSP offset must never be interpreted as an NX file-table index.
#include "../hle.h"
// Call the host implementations directly; no guest entry trampolines in this test.
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#include "../hle_fs.c"
#include <assert.h>

struct dm_flags g_flag;
uint64_t g_t0_ns;
__thread _Atomic int dm_host_work;
uint64_t now_ns(void) { return 0; }
void dm_guest_write_prepare(void *p, size_t n) { (void)p; (void)n; }
void dm_thread_service_request(void) {}
void *guest_sym(const char *name) { (void)name; return NULL; }
int plat_mem_region(uint64_t a, uint64_t *base, uint64_t *size, int *prot) {
    (void)a; (void)base; (void)size; (void)prot; return -1;
}
static int reads;
int pn_nsp_read(const romfs_img *m, const img_ent *e, uint64_t off, void *dst, size_t n) {
    assert(m->fd == -2 && e->a == 0x1742f5720ull && off == 2 && n == 4);
    memcpy(dst, "test", n); reads++; return 1;
}
const char *pn_nsp_describe(const romfs_img *m) { (void)m; return "synthetic dump"; }
const char *pn_nsp_last_error(void) { return "synthetic failure"; }
int main(void) {
    img_ent e = {.a = 0x1742f5720ull, .b = 6, .type = 1, .flags = IMG_ENT_NSP};
    romfs_img image = {.fd = -2, .n = 1, .e = &e};
    g_mnt[0].img = &image;
    char out[16] = {0}; size_t got = 0;
    assert(h_fs_ReadFile(&got, FH_OUT(IMG_HANDLE(0, 0)), 2, out, sizeof out) == RES_OK);
    assert(got == 4 && reads == 1 && !memcmp(out, "test", 4));
    got = 99;
    assert(h_fs_ReadFile(&got, FH_OUT(IMG_HANDLE(0, 0)), 6, out, sizeof out) == RES_OK);
    assert(got == 0 && reads == 1);
    puts("Direct NSP ReadFile routing and EOF: PASS");
    return 0;
}
