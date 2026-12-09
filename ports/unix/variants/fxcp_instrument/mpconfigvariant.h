// Full native SHM instrumentation, 32-bit pointer model.
#define MICROPY_CONFIG_ROM_LEVEL (MICROPY_CONFIG_ROM_LEVEL_EXTRA_FEATURES)
#include "../mpconfigvariant_common.h"
#define MICROPY_PY_SYS_SETTRACE (1)
#define MICROPY_PY_RANDOM_EXTRA_FUNCS (1)
void pe_vm_hook(void);
#define MICROPY_VM_HOOK_LOOP pe_vm_hook();
