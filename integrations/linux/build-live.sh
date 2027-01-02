#!/bin/bash
# Build the x86-64 live ISO in a disposable Debian or Ubuntu build VM.
set -euo pipefail

if [[ $# != 2 || $(id -u) != 0 ]]; then
    echo "Usage (as root in a build VM): $0 REPOSITORY OUTPUT.iso" >&2
    exit 2
fi
repo=$(realpath -- "$1")
out=$(realpath -m -- "$2")
if [[ ! -f "$repo/integrations/linux/desktop.py" || -e "$out" ]]; then
    echo "Expected the source checkout and an unused ISO output path." >&2
    exit 2
fi
work=$(mktemp -d /var/tmp/bezz-live.XXXXXXXX)
echo "Build directory: $work"
root=$work/root
debootstrap --arch=amd64 --variant=minbase --force-check-gpg trixie \
    "$root" http://deb.debian.org/debian

run() { chroot "$root" "$@"; }

cat > "$root/etc/apt/sources.list" <<'EOF'
deb http://deb.debian.org/debian trixie main
deb http://deb.debian.org/debian trixie-updates main
deb http://security.debian.org/debian-security trixie-security main
EOF

# Suppress daemon startup while configuring the guest filesystem.
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod 0755 "$root/usr/sbin/policy-rc.d"
export DEBIAN_FRONTEND=noninteractive
run apt-get update
run apt-get install -y --no-install-recommends \
    linux-image-amd64 initramfs-tools live-boot live-boot-initramfs-tools \
    systemd-sysv dbus lightdm lightdm-gtk-greeter \
    xserver-xorg-core xserver-xorg-input-libinput xserver-xorg-video-vesa \
    xserver-xorg-video-fbdev xauth x11-xkb-utils openbox fonts-dejavu-core \
    python3 python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 \
    squashfs-tools grub-pc-bin grub-efi-amd64-bin xorriso mtools
run apt-get clean
rm -f -- "$root/usr/sbin/policy-rc.d"

guest="$root/opt/bezzbrainos"
install -d "$guest/bezzbrainos" "$guest/integrations/linux" \
    "$guest/cloud-workspace/.opencode/agents"
# Include only runtime source files and the two public provider templates.
(cd "$repo" && find bezzbrainos -type f -name '*.py' -print0 | tar -cf - --null -T -) |
    tar --extract --file=- --directory="$guest" --no-same-owner
install -m 0644 "$repo/VERSION" "$repo/LICENSE" "$repo/bezz.py" "$guest/"
install -m 0755 "$repo/bezz" "$guest/bezz"
install -m 0644 "$repo/cloud-workspace/opencode.json" "$guest/cloud-workspace/"
install -m 0644 "$repo/cloud-workspace/.opencode/agents/direct-answer.md" \
    "$guest/cloud-workspace/.opencode/agents/"
install -m 0644 "$repo/integrations/linux/desktop.py" "$repo/integrations/linux/local.py" \
    "$guest/integrations/linux/"
install -m 0644 "$repo/integrations/linux/terminal.bashrc" "$repo/integrations/linux/live-openbox.xml" \
    "$guest/integrations/linux/"
install -m 0755 "$repo/integrations/linux/live-session.sh" "$guest/integrations/linux/"

run useradd -m -s /bin/bash bezz
run passwd -l root
# The live account has a locked password and no administrative group memberships.
run chown bezz:bezz /home/bezz
run chmod 0700 /home/bezz
install -d "$root/usr/local/bin"
cat > "$root/usr/local/bin/bezz" <<'EOF'
#!/bin/sh
exec /opt/bezzbrainos/bezz --data "${XDG_DATA_HOME:-$HOME/.local/share}/bezzbrainos/data" "$@"
EOF
chmod 0755 "$root/usr/local/bin/bezz"
install -d "$root/usr/share/xsessions" "$root/etc/lightdm/lightdm.conf.d"
cat > "$root/usr/share/xsessions/bezz.desktop" <<'EOF'
[Desktop Entry]
Name=BezzBrainOS
Comment=Desktop offline
Exec=/opt/bezzbrainos/integrations/linux/live-session.sh
Type=Application
EOF
cat > "$root/etc/lightdm/lightdm.conf.d/60-bezz-live.conf" <<'EOF'
[Seat:*]
autologin-user=bezz
autologin-user-timeout=0
autologin-session=bezz
user-session=bezz
greeter-session=lightdm-gtk-greeter
allow-guest=false
EOF
install -d "$root/etc/X11/xorg.conf.d"
cat > "$root/etc/X11/xorg.conf.d/60-bezz-keyboard.conf" <<'EOF'
Section "InputClass"
    Identifier "Bezz keyboard"
    MatchIsKeyboard "on"
    Option "XkbLayout" "it"
EndSection
EOF
run systemctl enable lightdm.service
run systemctl set-default graphical.target
printf 'bezz-live\n' > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 bezz-live\n' > "$root/etc/hosts"
# Start with fresh machine identity and no settings from the build VM.
truncate -s 0 "$root/etc/machine-id"
printf '# Resolver supplied by the running system.\n' > "$root/etc/resolv.conf"
find "$root/var/lib/apt/lists" "$root/var/log" -type f -delete

# Stage outside the guest tree, then expose the inputs inside the build chroot.
iso="$root/tmp/bezz-iso"
install -d "$iso/live" "$iso/boot/grub"
kernel=$(find "$root/boot" -maxdepth 1 -name 'vmlinuz-*' -type f | sort -V | tail -n 1)
version=${kernel##*/vmlinuz-}
install -m 0644 "$kernel" "$iso/live/vmlinuz"
install -m 0644 "$root/boot/initrd.img-$version" "$iso/live/initrd.img"
cat > "$iso/boot/grub/grub.cfg" <<'EOF'
set default=0
set timeout=3

menuentry "BezzBrainOS Live" {
    linux /live/vmlinuz boot=live ip=off noeject console=tty0 console=ttyS0,115200
    initrd /live/initrd.img
}
EOF
run mksquashfs / /tmp/bezz-iso/live/filesystem.squashfs -noappend -comp zstd -processors 2 -wildcards \
    -e 'boot/*' 'dev/*' 'proc/*' 'sys/*' 'run/*' 'tmp/*'
run grub-mkrescue -o /tmp/bezz-live.iso /tmp/bezz-iso --product-name=BezzBrainOS
run xorriso -indev /tmp/bezz-live.iso -report_el_torito plain
install -m 0644 "$root/tmp/bezz-live.iso" "$out"
sha256sum -- "$out"
