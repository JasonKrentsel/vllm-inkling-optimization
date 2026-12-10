#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

set -eu

lock=$1
cache=$2
destination=$3
offline=${4:-0}

mkdir -p "$cache" "$destination"
while read -r checksum url mirror; do
    archive="$cache/${url##*/}"
    if [ ! -f "$archive" ]; then
        if [ "$offline" = 1 ]; then
            printf 'Missing archived package %s\n' "$archive" >&2
            exit 1
        fi
        if ! curl --fail --location --silent --show-error --connect-timeout 10 \
            --max-time 30 --output "$archive.part" "$url"; then
            curl --fail --location --silent --show-error --retry 2 \
                --connect-timeout 10 --max-time 30 --output "$archive.part" "$mirror"
        fi
        printf '%s  %s\n' "$checksum" "$archive.part" | sha256sum -c
        mv "$archive.part" "$archive"
    fi
    printf '%s  %s\n' "$checksum" "$archive" | sha256sum -c
    dpkg-deb -x "$archive" "$destination"
done < "$lock"

test -r "$destination/usr/include/elfutils/libdwfl.h"
test -r "$destination/usr/include/gelf.h"
