#!/bin/sh
# Builds and runs the timing test on Linux or WSL, by default on the recordings in docs/captures:
#   sh run_host_test.sh [capture.bin ...]
set -e
here=$(dirname "$0"); out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
build() { clang++ -std=c++17 -O2 -Wall -I"$here/src" "$here/test_host/$1.cpp" -o "$out/$1" || g++ -std=c++17 -O2 -I"$here/src" "$here/test_host/$1.cpp" -o "$out/$1"; }
build test & a=$!; build test_ir_in & b=$!; build test_sleep & c=$!; build test_flat & d=$!; wait $a; wait $b; wait $c; wait $d
[ $# -gt 0 ] || set -- "$here"/../../docs/captures/*/cap*.bin "$here"/../../docs/captures/*/ir*.bin
"$out/test_ir_in" "$here/../../docs/captures" > "$out/in.txt" & b=$!
bad=0; "$out/test" "$@" || bad=1
wait $b || bad=1
cat "$out/in.txt"
"$out/test_sleep" || bad=1
"$out/test_flat" || bad=1
exit $bad
