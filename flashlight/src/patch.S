@ Ctyon CT07, LineageOS 14.1 (4PDA build, kernel 3.18.140+):
@ GPIO flashlight instead of the absent I2C flash chip.
@
@ The kernel drives the flash through constant_flashlight (leds_strobe.c), which talks
@ to an I2C LED driver at bus 2, address 0x63. The CT07 has no such chip: its LED hangs
@ on two GPIOs (device tree node "flashlight", compatible "mediatek,mt6735-flashlight"):
@   main_torch = GPIO21, main_flash = GPIO59.
@ This patch replaces three functions of that driver with what the stock driver did:
@   FL_Enable  -> GPIO59 = 0, GPIO21 = 1   (torch)
@   FL_Disable -> both pins 0
@   FL_Init    -> both pins 0 (output), no I2C
@ Calls the kernel's MediaTek GPIO API: mt_set_gpio_mode/dir/out(pin | 0x80000000, val).
@
@ Section addresses and the GPIO function addresses come from /proc/kallsyms of this
@ exact kernel (see tools/build.sh). Every section must fit inside the function it replaces.

	.syntax unified
	.arm

	.equ PIN_TORCH, 0x80000015	@ GPIO21 | GPIO flag (mt_gpio_pin_decrypt)
	.equ PIN_FLASH, 0x8000003b	@ GPIO59 | GPIO flag

@ ---- FL_Enable (0x10c bytes available, 0x90 used) ----
	.section .p_enable, "ax"
	.global fl_enable
fl_enable:
	mov	r12, sp
	push	{r11, r12, lr, pc}	@ APCS frame, like the rest of this kernel
	sub	r11, r12, #4
	ldr	r0, =PIN_FLASH
	mov	r1, #0
	bl	set_pin
	ldr	r0, =PIN_TORCH
	mov	r1, #1
	bl	set_pin
	mov	r0, #0
	ldm	sp, {r11, sp, pc}

	.global fl_off
fl_off:
	mov	r12, sp
	push	{r11, r12, lr, pc}
	sub	r11, r12, #4
	ldr	r0, =PIN_TORCH
	mov	r1, #0
	bl	set_pin
	ldr	r0, =PIN_FLASH
	mov	r1, #0
	bl	set_pin
	mov	r0, #0
	ldm	sp, {r11, sp, pc}

@ set_pin(r0 = pin | flag, r1 = level): GPIO mode 0, output, level
set_pin:
	mov	r12, sp
	push	{r4, r5, r11, r12, lr, pc}
	sub	r11, r12, #4
	mov	r4, r0
	mov	r5, r1
	mov	r1, #0
	bl	mt_set_gpio_mode
	mov	r0, r4
	mov	r1, #1
	bl	mt_set_gpio_dir
	mov	r0, r4
	mov	r1, r5
	bl	mt_set_gpio_out
	ldm	sp, {r4, r5, r11, sp, pc}
	.ltorg

@ ---- FL_Disable: tail call ----
	.section .p_disable, "ax"
	b	fl_off

@ ---- FL_Init: no I2C, just put both pins low ----
	.section .p_init, "ax"
	b	fl_off
