// FoxStream bridge for Peanuts host modules (audiosync, frametime ring buffer, live Vulkan overlay graph).
// Called once per presented game frame from dm/gfx/vk_android/vka_present.c.
#include <stdint.h>
#include <time.h>
#include "peanuts_audiosync.h"
#include "peanuts_frametime.h"
#include "peanuts_graph.h"

__attribute__((weak)) int nvn_game_fps(void);
__attribute__((weak)) int nxhost_fps_limit_get(void);

void fox_peanuts_tick(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    uint64_t now = (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
    int gfps = nvn_game_fps ? nvn_game_fps() : 60;
    int lim = nxhost_fps_limit_get ? nxhost_fps_limit_get() : 0;
    if (gfps <= 0) gfps = 60;
    pn_as_frame(now, (lim > 0 && lim < gfps) ? lim : gfps);
    pn_ft_push(now);
    pn_graph_frame();
}
