#!/bin/sh
set -eu
if [ "$(id -u)" -eq 0 ]; then echo 'Instala como usuario normal, sin sudo.'; exit 1; fi
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
target="$HOME/.local/share/jarvis-desktop-0.2.0"
mkdir -p "$target" "$HOME/.local/share/applications"
cp -a "$source_dir/." "$target/"
cat > "$HOME/.local/share/applications/jarvis-desktop.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=JARVIS Desktop
Comment=Proyectos locales, autoguardado y JARVIS web
Exec="$target/jarvis-desktop-0.2.0"
Icon=$target/icon.svg
Terminal=false
Categories=Development;
StartupNotify=true
DESKTOP
chmod 755 "$HOME/.local/share/applications/jarvis-desktop.desktop"
printf 'Instalado. Abre JARVIS Desktop desde el menú de aplicaciones.\n'
