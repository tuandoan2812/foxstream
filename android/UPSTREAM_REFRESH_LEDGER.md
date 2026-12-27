# Combined Android refresh ledger

Reviewed nxnative `d9850eefce84c3c996bc6e1b292f0f02de05c3e1..b901c01add74eb1494eda89f08af40ac8f02dde3` and Peanuts `15348bac7b25225cb87d0514541c5ac2606242d1..6f5ad34920832e3c1a1967c9f641373c9c619241`.
The integration baseline is FoxStream's `android` branch at `2bef3e4c2a5fff10bf200c35c6dbcba59ece86a2`.

## nxnative range

| Commit | Decision and reason |
| --- | --- |
| b901c01 | Apple haptics interruption handling; no Android haptics replacement. |
| 4b23fb1 | Not ported: its `hle_ldn.c` state machine is absent from this Android integration; FoxStream's selected Peanuts link-play modules are a different implementation. |
| 685b700 | Ported DLC enumeration synchronization, preserving Android filtering. |
| b12e2e9 | Not ported: decouples the Metal chain translation unit and Mac host test makefiles; Android has its own CMake build. |
| 1bc7444 | Ported NVN ZCull sizing formula and executable C regression. |
| 52eda66 | Metal auxiliary pipelines/function constants; no Vulkan pipeline code copied. |
| 289df28 | Ported movie Configure locking around codec configuration. |
| 3eb5105 | Metal fill-buffer cache; Android uses Vulkan fill commands. |
| f3476ae | Metal implementation of guest Vulkan depth resolve/store actions; not Android's Vulkan replay. |
| f88bdde | Ported EOS timestamp ordering to software and Android hardware queue paths. |
| a868b5c | Ported Ounce SDC shader parsing; retained Android targeted ZIP scans; added SnowRunner profile and metadata. |
| 67b5e6d | Mac focus/quit prompt; no Android frontend change. |
| 5d0e6ab | Not ported: physical backing conflict tracking depends on a newer sparse-pool/Metal deferred-write implementation absent here. No claim this potential Android equivalent is fixed. |
| f272202 | Metal pre-fragment attachment feedback handling; Android retains its own `bar_hazard`/feedback implementation. |
| 964e92c | Adapted consumer exclusion for AudioOut Flush and OutputStream Purge to synchronous Android backend stop/restart. |
| cd3a711 | Added Super Meat Boy 3D profile and pipeline metadata. |
| bb79c84 | Not ported: newer multi-user cloud-save API and shared-program save identity differ from this host's save implementation. Save locations and migrations are unchanged by this bundle. |
| 6d4bd4b | Metal shader reflection/argument encoder storage; no Android descriptor ABI change. |
| 4303ffa | Metal resource ownership/residency refactor; no Android resource lifetime rewrite. |

## Peanuts range

Merge commits 6f5ad34, 9e0f165, 1330f46, 26e366f and 43d14c8 were reviewed through the net changes in the range, not counted as empty fixes.

| Change | Decision and reason |
| --- | --- |
| c5c6a42 companion main-thread stack reads | Not imported: `rt_mem_allowed` and the companion runtime it protects are absent from FoxStream's selected modules. |
| bec2a16 mod-kit question flow | Peanuts ModShare/KitImport architecture absent; no unused activity copied. |
| 83e49fd mod build cancellation | Peanuts ModBuildService/Prepare architecture absent; existing FoxStream PackService remains. |
| b233f32 library rescan after kit changes | Peanuts PNK kit registry/event flow absent; no arbitrary rescan added to FoxStream. |
| 0e847ae guest Vulkan/SPIR-V PNK overlay | PnkStore overlay absent; existing FoxStream profile parser is retained. |
| 1a543e1 versioned binary GenericProfile regeneration | Peanuts binary profile format differs from FoxStream's validated runtime TSV profiles; no foreign binary format imported. |
| 1239ce5 stream ZIP import | Ported to PackUi/PackZip, with upstream JVM stream tests and existing FoxStream safety checks. PNK shader-table whitelist changes have no PNK store to update here. |

## RE Engine additions

The latest nxnative RE Engine mesh fixes were also checked at the pinned head: packed primitive words, raw non-skew ISBE scratch and SoA readback. They are adapted in `InstEmitAmpereMesh`, `MeshShaderInfo` and `SpirvMeshEntry`, not pasted into the Metal-only stage wrapper. The portable shared-memory budget remains enforced. The RE Engine FPS matcher retains function-boundary and accessor agreement checks.

This bundle does not promise arbitrary new games will render correctly, fix every engine bug, or reach 60 fps. Rebuild the translator from source and test the new shader chain on device. Native SPIR-V validation and compute conversion establish structural compatibility, not correct gameplay pixels.
