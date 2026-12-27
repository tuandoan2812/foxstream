# RE Engine and compatible runtime updates

This update preserves the independent Android renderer, runtime profiles and opt-in compatibility trials. It reuses the existing FoxStream sync, chain verification and shader-audit tooling rather than replacing it.

## Included

- **NVN ZCull sizing:** use the non-adaptive Tegra formula documented by nxnative `1bc7444`: 32 bytes per aligned 32-by-32 tile and layer, plus 224 bytes of headers; non-depth/stencil formats report zero and standalone stencil requires the support flag. The earlier placeholder could make games allocate an incorrectly sized swapchain pool.
- **DLC enumeration:** publish the complete filtered list once with `pthread_once` (nxnative `685b700`). Keep Android's usable-content filtering and big-host-stack hooks.
- **RE Engine MaxFps recognition:** recognize equivalent timing loops using different floating-point registers and store/compare order. Retain accessor agreement and function-boundary checks, and keep the other engine matchers. This improves recognition; it is not a graphics fix or an unconditional frame-rate unlock.
- **Native SPIR-V mesh primitive stores:** adapt ISBEWR mode `0x88` as four big-endian byte stores at the aligned address. FoxStream stores each primitive byte as one uint, unlike the upstream Metal stage-memory layout. Keep the existing Android zero-count behavior, task payload, ordinary byte stores and output-plane paths.

- **Native non-skew ISBE memory and output readback:** adapt upstream's raw output-area addressing to the Android native mesh path. Reserve padded SoA planes plus the scratch bytes in control +0x5c, retain byte/halfword writes with CAS, and scatter output after a workgroup barrier. Primitive bytes remain separate. Programs exceeding the portable shared-memory budget are reported as unsupported. This implementation reaches Android's compute mesh-emulation path as well as native mesh.
- **Movie decoder configuration:** serialize configuration with the decoder pump's existing mutex (nxnative `289df28`), keeping the Android codec and guest-call interfaces.
- **Codec EOS timestamps:** an EOS without a picture uses the later of the packet timestamp and last delivered picture, including Android's deferred hardware-picture queue (nxnative `f88bdde`). Stop/Flush clear the history.
- **Audio purge:** exclude the active consumer before reclaiming queued buffers, reusing Android's existing synchronous AAudio stop/restart rather than Apple's AudioUnit hold protocol (adapted from `964e92c`).
- **Saber Switch 2 caches:** recognize Ounce SDC names and NVN2 records, skip non-shader asset ZIPs during a full Saber scan, and preserve Android's explicit targeted-member scans (`a868b5c`). Add upstream SnowRunner and Super Meat Boy 3D profiles and pipeline metadata. Their upstream gameplay reports describe Mac, not Android validation.
- **Peanuts pack import:** port the ContentResolver stream fallback from `1239ce5` for documents without a local path. Cache the ZIP temporarily, enforce free-space checks, keep all existing FoxStream staging/validation/swap checks, and clean up after success or failure.

## Build integration

The APK workflow adds one source rebuild/verification step using the existing `fox_chain_verify.py --sync --rebuild-dotnet`, before preparing the on-device packer stage. This regenerates portable translator binaries, fingerprints and headers from the uploaded source. The existing stage freshness check rebuilds its native Android translator when needed. Signing, application IDs, release versions, channels and updater behavior are unchanged.

The source upload intentionally contains no generated DLLs, shared libraries, lock file or chain headers. Do not bypass the source rebuild step or mix an old translator with newly generated headers. Shader libraries for testing the new instruction handling must be built with the new translator; validating SPIR-V alone does not establish correct gameplay.

## Scope of upstream review

The complete reviewed ranges and per-change decisions are in [UPSTREAM_REFRESH_LEDGER.md](UPSTREAM_REFRESH_LEDGER.md). This is a combined Android integration of compatible changes, not a wholesale replacement of FoxStream with either fork. Apple rendering/ownership code and Peanuts' absent companion/PNK/mod-kit architecture are not copied into unused paths. Upstream multi-user cloud-save and physical-backing changes require additional integration before they can be claimed here.

## Validation

The native task/mesh SPIR-V suite, Ampere memory tests and FPS matchers run against an isolated Windows translator and Vulkan SDK tools. A native C test executes the actual ZCull formula on synthetic descriptors. Android host compilation/linking and chain/catalog verification are also checked. Game testing on system and Turnip drivers remains necessary; no claim is made that Kunitsu's black screen is resolved.
