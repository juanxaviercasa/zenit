#!/bin/sh
# Launch interactively as the signed-in local user. Never starts a background service.
set -eu
agent_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
lab_dir="${1:-$HOME/Documentos/proyectos-ai/laboratorio-jarvis}"
mkdir -p -- "$lab_dir"
exec python3 "$agent_dir/agent.py" --server https://jarvis.forjavia.site --root "$lab_dir" --token-file "$HOME/.config/jarvis/local-agent-token" --poll-seconds 20
