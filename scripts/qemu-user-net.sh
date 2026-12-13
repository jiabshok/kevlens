#!/bin/bash
# Boot an mkqnximage QEMU image (QNX SDP 8.0) where KVM and tap/bridge are unavailable
# (e.g. inside a container): TCG software emulation + user-mode networking.
#
#   Build the image first, in an empty directory:
#     mkqnximage --type=qemu --arch=x86_64 --cpu=2 --ram=1G --hostname=qnxdemo \
#                --ssh-ident=$HOME/.ssh/qnxvm.pub --python=no --noprompt
#   Then:  QNXVM=/path/to/that/dir scripts/qemu-user-net.sh
#
# - Guest ssh is forwarded to host port 2222:  ssh -i ~/.ssh/qnxvm -p 2222 root@127.0.0.1
# - The serial console is a unix socket ($QNXVM/console.sock), e.g. `socat - UNIX-CONNECT:...`.
# - The Nehalem CPU model hangs at boot under TCG; Haswell-noTSX-IBRS works.
# - Under TCG, the guest sshd crashes in OpenSSL's CPU-feature probe. Start it from the
#   serial console with:  OPENSSL_ia32cap=:0 /system/bin/sshd -f /system/etc/ssh/sshd_config
set -eu
QNXVM=${QNXVM:-$HOME/qnxvm}
cd "$QNXVM"
pkill -f "qemu-system-x86_64.*qnxvm" 2>/dev/null || true
sleep 1
rm -f console.sock
qemu-system-x86_64 -name qnxvm -smp 2 -cpu "${QCPU:-Haswell-noTSX-IBRS}" -m 1G \
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 -device virtio-net-pci,netdev=net0 \
  -pidfile output/qemu.pid -nographic -kernel output/ifs.bin \
  -serial "unix:$QNXVM/console.sock,server,nowait" \
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 \
  $(cat output/build/qemu_options) </dev/null >output/qemu.stderr 2>&1 &
echo "qemu pid $!"
