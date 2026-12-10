#include "boot.h"

#define EFIAPI __attribute__((ms_abi))
#define EFI_INVALID_PARAMETER (UINT64_C(0x8000000000000000) | 2)
#define EFI_UNSUPPORTED (UINT64_C(0x8000000000000000) | 3)

typedef uint64_t efi_status;
typedef efi_status (EFIAPI *get_memory_map_fn)(size_t *, void *, size_t *, size_t *, uint32_t *);
typedef efi_status (EFIAPI *exit_boot_services_fn)(void *, size_t);

struct efi_boot_services {
    unsigned char before_get_memory_map[56];
    get_memory_map_fn get_memory_map;
    unsigned char before_exit_boot_services[168];
    exit_boot_services_fn exit_boot_services;
};

struct efi_system_table {
    unsigned char before_boot_services[96];
    const struct efi_boot_services *boot_services;
};

_Static_assert(offsetof(struct efi_system_table, boot_services) == 96, "UEFI system table ABI");
_Static_assert(offsetof(struct efi_boot_services, get_memory_map) == 56, "GetMemoryMap ABI");
_Static_assert(offsetof(struct efi_boot_services, exit_boot_services) == 232, "ExitBootServices ABI");

static _Alignas(16) unsigned char memory_map[64 * 1024];
static struct boot_info info;

// This initialized pointer gives the PE image a relocation the firmware applies at load time.
static const char *volatile entry_message = "ROBOT_UEFI_ENTRY build=" ROBOT_BUILD_ID "\n";

efi_status EFIAPI efi_main(void *image, const struct efi_system_table *system)
{
    uart_init();
    uart_write(entry_message);

    if (system == NULL || system->boot_services == NULL) {
        uart_write("ROBOT_BOOT_ERROR missing_boot_services\n");
        return EFI_UNSUPPORTED;
    }

    const struct efi_boot_services *services = system->boot_services;
    // Cache these before the first exit attempt, which may partially shut the table down.
    get_memory_map_fn get_memory_map = services->get_memory_map;
    exit_boot_services_fn exit_boot_services = services->exit_boot_services;
    for (unsigned attempt = 0; attempt < 3; ++attempt) {
        size_t map_key = 0;
        info.memory_map = memory_map;
        info.memory_map_size = sizeof(memory_map);
        efi_status status = get_memory_map(&info.memory_map_size, memory_map, &map_key,
                                           &info.descriptor_size, &info.descriptor_version);
        if (status != 0) {
            uart_write("ROBOT_BOOT_ERROR get_memory_map\n");
            return status;
        }
        status = exit_boot_services(image, map_key);
        if (status == 0) {
            boot_enter_kernel(&info);
        }
        if (status != EFI_INVALID_PARAMETER) {
            uart_write("ROBOT_BOOT_ERROR exit_boot_services\n");
            return status;
        }
    }
    uart_write("ROBOT_BOOT_ERROR stale_memory_map\n");
    return EFI_INVALID_PARAMETER;
}
