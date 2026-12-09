# Full Linux fxcp_instrument

Build: `make -C ports/unix VARIANT=fxcp_instrument` (GCC multilib required). This is the 32-bit CPU framebuffer/SHM host, not the counter-only fxcp_headless variant. Both OSes share the renderer, trace, heap, input and USB ring ABI. Set PE_MAP to a preinitialized 1 MiB PEI1 mapping. Linux uses MAP_SHARED and polling for checkpoint notifications; Windows named events are optional. Fonts remain limited to the built-in ASCII host bitmaps. All times are host measurements.
