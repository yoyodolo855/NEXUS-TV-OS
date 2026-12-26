// SPDX-License-Identifier: GPL-2.0-only
// Host-only test. The generated header contains the real table and matcher.
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint8_t u8, __u8;
typedef uint16_t u16, __u16;
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#include "matcher.h"

int main(void)
{
	const struct id_table *usb = btrtl_match_ic(0x8821, 12, 8, HCI_USB, 0);
	const struct id_table *uart = btrtl_match_ic(0x8821, 12, 8, HCI_UART, 0);

	assert(usb && !usb->config_needed);
	assert(!strcmp(usb->fw_name, "rtl_bt/rtl8821c_fw.bin"));
	assert(!strcmp(usb->cfg_name, "rtl_bt/rtl8821c_config"));
	assert(!btrtl_match_ic(0x8821, 13, 8, HCI_UART, 0));
	assert(!btrtl_match_ic(0x8821, 12, 7, HCI_UART, 0));
	assert(!btrtl_match_ic(0xffff, 12, 8, HCI_UART, 0));
	assert(!btrtl_match_ic(0x8821, 12, 8, 0xff, 0));
#ifdef BASELINE
	assert(!uart);
	puts("Baseline UART: no match; USB: 8821C");
#else
	assert(uart && uart->config_needed && uart->has_rom_version && uart->has_msft_ext);
	assert(!strcmp(uart->fw_name, "rtl_bt/rtl8821cs_fw.bin"));
	assert(!strcmp(uart->cfg_name, "rtl_bt/rtl8821cs_config"));
	printf("Synthetic UART 8821/000c/08: %s, %s.bin required; USB: 8821C\n",
	       uart->fw_name, uart->cfg_name);
#endif
	return 0;
}
