# FoxStream native SPIR-V mesh revision 2026-12-27

This local vendor revision adapts nxnative's ISBEWR.O.PRIM.32 correction from
`tuandoan2812/nxnative_custom` at `b901c01add74eb1494eda89f08af40ac8f02dde3`
to FoxStream's existing `InstEmitAmpereMesh.AStageMemory` implementation.
That native TaskEXT/MeshEXT path stores each primitive byte as one uint, unlike
nxnative's Metal stage-memory representation. A packed 32-bit big-endian store
therefore becomes four byte-value stores at the aligned address. Task payload,
ordinary 8-bit primitive stores retain their existing representation.

This is a source revision, not a binary drop. Rebuild the translator and source
fingerprints/chain using the existing build tooling before distributing it.
This revision also adapts non-skew ISBE output memory to native SPIR-V:
0xb8 and 0xf8 share a byte-addressed array of padded SoA planes followed by
the control section's +0x5c scratch bytes. Readback and narrow-store programs
are detected before emitting stores. Narrow stores merge with compare-and-swap;
output scattering follows the body's workgroup barrier, with another barrier
before copy-out. Write-only word-sized SoA programs keep their existing path.

The backing allocation participates in the portable shared-memory budget.
Oversized programs are reported as unsupported rather than aliasing scratch.
Tests cover native mesh modules and conversion through Android's actual compute
mesh-emulation implementation. Device gameplay validation remains outstanding.
