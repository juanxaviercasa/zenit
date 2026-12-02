#!/bin/sh
set -u
printf '\033]0;JARVIS · Kali local\007'
printf 'Conectando Kali con JARVIS…\nMantén esta terminal abierta. Ctrl+C desconecta.\nElige la política de aprobación en JARVIS; sin autorización, se pide confirmar.\n\n'
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/jarvis-kali-$(id -u).lock"
if ! flock -n 9; then
  printf 'El conector ya está abierto en otra terminal.\nPulsa Enter para cerrar esta ventana.'
  read -r reply
  exit 0
fi
"$HOME/.local/share/jarvis-kali/start.sh"
result=$?
if [ "$result" -ne 0 ] && [ "$result" -ne 130 ]; then
  printf '\nEl conector terminó (código %s). Pulsa Enter para cerrar.' "$result"
  read -r reply
fi
exit "$result"
