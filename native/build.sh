#!/usr/bin/env bash
set -eu
core=${1:?Pass the digiKam 7.5 source core directory}
lib=${2:-/usr/lib/digikam}
includes=()
while read -r dir; do
    includes+=("-I$dir")
done < <(find "$core/libs" "$core/app/utils" -name '*.h' -printf '%h\n' | sort -u)
g++ -std=c++17 -fPIC -O2 "${includes[@]}" "$(dirname "$0")/render.cpp" \
    "$lib/libdigikamcore.so.7.5.0" -Wl,-rpath,"$lib" \
    $(pkg-config --cflags --libs Qt5Widgets Qt5Network Qt5Xml Qt5Concurrent) \
    -o digikam-render
