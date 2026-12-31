#!/usr/bin/env sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
dest="${HOME}/.yuejian/plugins/yuejian-specialty"
mkdir -p "$dest"
cp -R "$here"/. "$dest"/
printf 'Installed optional YueJian plugin to %s\n' "$dest"
printf 'Set YJ_YUEJIAN_MODEL_PATH and YJ_YUEJIAN_DATA_CONTRACT explicitly before enabling.\n'
