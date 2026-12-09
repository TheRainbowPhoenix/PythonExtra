#define MICROPY_CONFIG_ROM_LEVEL                (MICROPY_CONFIG_ROM_LEVEL_FULL_FEATURES)
#define MICROPY_GC_SPLIT_HEAP                   (1)
#define MICROPY_GC_SPLIT_HEAP_AUTO              (1)

#define MICROPY_PY_SYS_SETTRACE (1)
void pe_vm_hook(void);
#define MICROPY_VM_HOOK_LOOP pe_vm_hook();
