# Build rtdemo with the QNX SDP 8.0 toolchain.
#   source ~/qnx800/qnxsdp-env.sh      # sets QNX_HOST / QNX_TARGET and PATH
#   make                                # x86_64 target (QEMU)
#   make ARCH=aarch64le                 # e.g. Raspberry Pi 4/5
QCC   ?= qcc
ARCH  ?= x86_64
CFLAGS ?= -O2 -Wall -Wextra -std=gnu11

rtdemo: rtdemo.c
	$(QCC) -Vgcc_nto$(ARCH) $(CFLAGS) -o $@ $<

clean:
	rm -f rtdemo

.PHONY: clean
