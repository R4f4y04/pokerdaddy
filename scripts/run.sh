#!/usr/bin/env sh
set -eu
task_root="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
if [ ! -f "$task_root/build/CMakeCache.txt" ]; then
  cmake -S "$task_root" -B "$task_root/build" -G Ninja -DCMAKE_BUILD_TYPE=Release
fi
cmake --build "$task_root/build" --config Release --parallel
exec python3 "$task_root/server.py" "$@"
