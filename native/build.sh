#!/usr/bin/env bash
set -eu
core=${1:?Pass the digiKam 7.5 source core directory}
lib=${2:-/usr/lib/digikam}
# Only import declarations from the installed shared library. digiKam
# normally generates these visibility headers while building its own targets.
headers=$(mktemp -d)
trap 'rm -rf "$headers"' EXIT
echo '#define DIGIKAM_EXPORT Q_DECL_IMPORT' > "$headers/digikam_core_export.h"
touch "$headers/digikam_database_export.h" "$headers/digikam_gui_export.h"
includes=("-I$headers")
while read -r dir; do
    includes+=("-I$dir")
done < <(find "$core/libs" "$core/app/utils" -name '*.h' -printf '%h\n' | sort -u)
g++ -std=c++17 -fPIC -O2 "${includes[@]}" "$(dirname "$0")/render.cpp" \
    "$lib/libdigikamcore.so.7.5.0" -Wl,-rpath,"$lib" \
    $(pkg-config --cflags --libs Qt5Widgets Qt5Network Qt5Xml Qt5Concurrent) \
    -o digikam-render
