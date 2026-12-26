// The launcher selects exactly one program before publishing Native.load to callers.
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include "catalog.inc"

const dm_profile_t *dm_selected;
static dm_profile_t runtime_profile;
static char runtime_text[16384];

__attribute__((visibility("default")))
int nxhost_select(const char *title, int program) {
    if (dm_selected && dm_selected == &runtime_profile)
        return program == 0 && !strcmp(title, dm_selected->title);
    for (size_t i = 0; i < sizeof catalog / sizeof *catalog; ++i) {
        const dm_profile_t *p = &catalog[i];
        if (p->program == program && !strcmp(p->title, title)) {
            if (dm_selected) return dm_selected == p;
            dm_selected = p;
            return 1;
        }
    }
    return 0;
}

// Selected before any host thread starts, exactly like the immutable catalog.
// Known titles always retain their compiled profile and build-specific fixes.
__attribute__((visibility("default")))
int nxhost_select_runtime(const char *title, int program, const char *text) {
    if (nxhost_select(title, program)) return 1;
    if (dm_selected || program || !title || strlen(title) != 16 || !text || strlen(text) >= sizeof runtime_text) return 0;
    for (int i = 0; i < 16; i++) if (!strchr("0123456789ABCDEF", title[i])) return 0;
    if ((strncmp(title, "01", 2) && strncmp(title, "04", 2)) || strcmp(title + 14, "00")) return 0;
    for (size_t i = 0; i < sizeof catalog / sizeof *catalog; i++)
        if (!strcmp(catalog[i].title, title)) return 0;
    dm_profile_t p = catalog[title[1] == '4' ? DM_RUNTIME_SW2 : DM_RUNTIME_SW1];
    strcpy(runtime_text, text);
    const char *keys[] = {"schema", "ID", "NAME", "ROMFS_MARKER", "MODULES", "PROGRAM_ID", "NMOD", "MEM_RESERVE", "MEM_ALIAS", "MEM_STACK", "APP_POOL", "SYS_RESOURCE", "CORE_MASK", "PAD_LAYOUT", "OPMODE"};
    unsigned seen = 0;
    int modules = 0, main = 0;
    char *save = NULL;
    for (char *line = strtok_r(runtime_text, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        size_t len = strlen(line);
        if (len && line[len - 1] == '\r') line[len - 1] = 0;
        char *value = strchr(line, '\t');
        if (!value) return 0;
        *value++ = 0;
        if (strlen(value) > 1024) return 0;
        for (char *c = value; *c; c++) if ((unsigned char)*c < 32) return 0;
        size_t key = 0;
        while (key < sizeof keys / sizeof *keys && strcmp(line, keys[key])) key++;
        if (key == sizeof keys / sizeof *keys || (seen & (1u << key))) return 0;
        seen |= 1u << key;
        if (key == 0) { if (strcmp(value, "foxstream-profile-1")) return 0; }
        else if (key == 1) { if (strcmp(value, title)) return 0; p.title = p.p_id = value; }
        else if (key == 2) { if (!*value) return 0; p.p_name = value; }
        else if (key == 3) p.p_romfs_marker = value;
        else if (key == 4) {
            memset(p.p_modules, 0, sizeof p.p_modules);
            char *ms = NULL;
            for (char *m = strtok_r(value, " ", &ms); m; m = strtok_r(NULL, " ", &ms)) {
                if (modules == 16) return 0;
                if (!strcmp(m, "main")) main++;
                else if (strcmp(m, "sdk")) {
                    if (strncmp(m, "subsdk", 6) || strlen(m) < 7 || strlen(m) > 8 || strspn(m + 6, "0123456789") != strlen(m + 6)) return 0;
                }
                for (int j = 0; j < modules; j++) if (!strcmp(m, p.p_modules[j])) return 0;
                p.p_modules[modules++] = m;
            }
        } else {
            if (!*value || strspn(value, "0123456789") != strlen(value)) return 0;
            char *end;
            errno = 0;
            uint64_t n = strtoull(value, &end, 10);
            if (errno || *end || !runtime_number(&p, line, n)) return 0;
        }
    }
    if (seen != (1u << (sizeof keys / sizeof *keys)) - 1 || main != 1 || modules != p.p_nmod) return 0;
    if (p.p_mem_alias + p.p_mem_stack + UINT64_C(0x10000000) >= p.p_mem_reserve) return 0;
    if ((p.p_mem_reserve | p.p_mem_alias | p.p_mem_stack | p.p_app_pool | p.p_sys_resource) & 0xfff) return 0;
    runtime_profile = p;
    dm_selected = &runtime_profile;
    return 1;
}

const char *dm_catalog_program(int index) {
    if (dm_selected == &runtime_profile) return index == 0 ? runtime_profile.p_name : NULL;
    for (size_t i = 0; i < sizeof catalog / sizeof *catalog; ++i)
        if (catalog[i].program == index && !strcmp(catalog[i].title, dm_selected->title))
            return catalog[i].p_name;
    return NULL;
}
