# Surveyed runtime profiles

Adding an unlisted AArch64 main-program title (01/04 platform byte, program 0)
runs the existing survey. `profile_guess.py` reads the actual modules, imports,
NPDM memory/core capabilities and engine evidence. `runtime_profile.py` exports
the launcher row and a versioned, bounded native configuration. Publication to
the app's private `runtime-profiles` directory happens after the survey succeeds.

Built-in catalog entries retain priority. Unknown titles use generic rows with
empty game-specific tables and shader recipes; no unrelated title is used as a
template. Native selection validates required fields, numeric bounds, module
names, title identity and the memory partition before publishing one immutable
selection for the game process. Runtime discovery currently handles main
programs, not guessed secondary-program upgrades or 32-bit ARM executables.

Prepare uses a `runtime-games` overlay, separate from an existing title's
`adaptive-games` overlay. Its generated profile is used by code rewrite, split,
shader compilation and pack creation. The shader layer and decoder processes
also resolve the persisted profile. Existing catalog profiles keep their
normal preparation and build-gated patches.

This creates a runnable configuration and permits preparation/launch attempts.
Engine APIs, unsupported GPU instructions and game-specific rendering behavior
can still require implementation; a generated profile is not a compatibility
claim for every game.

## NVN2 shader/host bridge

Graphics jobs provide the stage's constant bank (25 through 29 for VS through
PS). Compute jobs provide both push-block sizes from control bytes 0xa9/0xaa,
plus their workgroup and shared-memory sizes even without a full split's fact
table. Missing block 1 shifts the uniform/texture tables: Kunitsu compute shader
756ebb1fad4e33b5 then reads image handles as separate texture handles.

The host records the push call's block index and retains eight independent
256-byte blocks in each graphics/compute group. Vulkan exposes the full 0x800
bytes at c[24]; the shared Metal state has the same bounds. Legacy block-0
modules remain readable through the ABI compatibility table. Old NVN2 compute
entries are regenerated through the runtime layer before dispatch when their
frontend chain differs, so a shader-cache update actually replaces stale code.

Tests: `android/host/tests/test_runtime_profile.py`,
`dm/tools/tests/test_android_runtime_profile.py`, `t_android_runtime_profile.c`,
`test_dmsh_cs_lmem.py`, `t_android_shlib.c` and `t_nvn_dpool.c`.
