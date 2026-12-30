#!/bin/sh
# Builds and runs the timing test on Linux or WSL, by default on the recordings in docs/captures:
#   sh run_host_test.sh [capture.bin ...]
set -e
here=$(dirname "$0"); out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
clang++ -std=c++17 -O2 -Wall -I"$here/src" "$here/test_host/test.cpp" -o "$out/t" || g++ -std=c++17 -O2 -I"$here/src" "$here/test_host/test.cpp" -o "$out/t"
[ $# -gt 0 ] || set -- "$here"/../../docs/captures/*/cap*.bin "$here"/../../docs/captures/*/ir*.bin
"$out/t" "$@"
