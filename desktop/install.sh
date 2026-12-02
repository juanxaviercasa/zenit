#!/bin/sh
set -eu
if [ "$(id -u)" -eq 0 ]; then echo 'Instala como usuario normal, sin sudo.'; exit 1; fi
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
install_home="${JARVIS_INSTALL_HOME:-$HOME}"
version=$(ELECTRON_RUN_AS_NODE=1 "$source_dir/jarvis-bin" -e 'process.stdout.write(require(process.argv[1]).version)' "$source_dir/resources/app/package.json")
case "$version" in ''|*[!0-9.]*) echo 'Versión de aplicación inválida'; exit 1;; esac
target="$install_home/.local/share/jarvis-desktop-$version"
mkdir -p "$target" "$install_home/.local/share/applications"
cp -a "$source_dir/." "$target/"
test -x "$target/jarvis-desktop" || { echo "No se encuentra el ejecutable instalado"; exit 1; }
cat > "$install_home/.local/share/applications/jarvis-desktop.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Zenit Desktop
Comment=Proyectos locales, autoguardado y tu asistente web
Exec="$target/jarvis-desktop"
Icon=$target/icon.svg
Terminal=false
Categories=Development;
StartupNotify=true
DESKTOP
chmod 755 "$install_home/.local/share/applications/jarvis-desktop.desktop"
for desktop_dir in "$install_home/Desktop" "$install_home/Escritorio"; do
  shortcut="$desktop_dir/JARVIS Desktop.desktop"
  if [ -f "$shortcut" ]; then mv "$shortcut" "$desktop_dir/Zenit Desktop.desktop"; fi
  if [ -f "$desktop_dir/Sofía Desktop.desktop" ]; then mv "$desktop_dir/Sofía Desktop.desktop" "$desktop_dir/Zenit Desktop.desktop"; fi
  if [ -f "$desktop_dir/Espacio IA Desktop.desktop" ]; then mv "$desktop_dir/Espacio IA Desktop.desktop" "$desktop_dir/Zenit Desktop.desktop"; fi
  if [ -f "$desktop_dir/Zennik Desktop.desktop" ]; then mv "$desktop_dir/Zennik Desktop.desktop" "$desktop_dir/Zenit Desktop.desktop"; fi
  shortcut="$desktop_dir/Zenit Desktop.desktop"
  if [ -f "$shortcut" ]; then
    cp "$install_home/.local/share/applications/jarvis-desktop.desktop" "$shortcut"
    chmod 755 "$shortcut"
  fi
done
printf 'Instalado. Abre Zenit Desktop desde el menú de aplicaciones.\n'
