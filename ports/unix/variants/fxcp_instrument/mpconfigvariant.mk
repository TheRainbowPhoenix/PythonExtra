# Match the calculator's 32-bit pointer/GC model.
MICROPY_FORCE_32BIT = 1

# A self-contained headless host: no optional submodule / native SSL dependencies.
FROZEN_MANIFEST =
MICROPY_PY_BTREE = 0
MICROPY_PY_FFI = 0
MICROPY_PY_SOCKET = 0
MICROPY_PY_THREAD = 0
MICROPY_PY_TERMIOS = 0
MICROPY_PY_SSL = 0
MICROPY_USE_READLINE = 0

# Reuse the full renderer, shared memory ABI and trace hooks across hosts.
CFLAGS_EXTRA += -DPE_HOST_INSTRUMENT=1 -I../windows/variants/fxcp_instrument
