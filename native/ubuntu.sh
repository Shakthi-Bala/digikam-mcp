#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
archive="$tmp/digikam.tar.xz"
curl -fsSL --retry 3 https://archive.ubuntu.com/ubuntu/pool/universe/d/digikam/digikam_7.5.0.orig.tar.xz -o "$archive"
echo "cc143dcdba0ab138036d78cd80b29d5cfd32bceb2c3e74e46b363a661dfca780  $archive" | sha256sum -c -
tar -xf "$archive" -C "$tmp" digikam-7.5.0/core
bash "$(dirname "$0")/build.sh" "$tmp/digikam-7.5.0/core" "${1:-/usr/lib/digikam}"
