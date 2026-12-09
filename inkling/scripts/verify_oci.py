#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Verify all manifest, config and layer digests in an OCI image archive."""

import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path

SHA256 = re.compile(r"sha256:([a-f0-9]{64})\Z")


def verify(open_file, expected):
    with open_file("index.json") as file:
        index = json.load(file)
    manifests = set()
    verified = {}

    def check(descriptor):
        digest = descriptor["digest"]
        size = descriptor["size"]
        match = SHA256.fullmatch(digest)
        if not match:
            raise ValueError(f"Invalid OCI digest: {digest}")
        if digest in verified:
            if size != verified[digest]:
                raise ValueError(f"Conflicting sizes for {digest}")
            return
        media_type = descriptor["mediaType"]
        is_manifest = media_type.endswith(
            (
                ".manifest.v1+json",
                ".index.v1+json",
                ".manifest.v2+json",
                ".list.v2+json",
            )
        )
        with open_file("blobs/sha256/" + match[1]) as file:
            checksum = hashlib.sha256()
            actual_size = 0
            for chunk in iter(lambda: file.read(4 * 1024 * 1024), b""):
                checksum.update(chunk)
                actual_size += len(chunk)
            if checksum.hexdigest() != match[1] or actual_size != size:
                raise ValueError(f"Checksum or size mismatch for {digest}")
            if is_manifest:
                file.seek(0)
                manifest = json.load(file)
        verified[digest] = size
        if is_manifest:
            manifests.add(digest)
            for child in manifest.get("manifests", []) + manifest.get("layers", []):
                check(child)
            if "config" in manifest:
                check(manifest["config"])

    for descriptor in index["manifests"]:
        check(descriptor)
    if not manifests:
        raise ValueError("The archive contains no recognized image manifest")
    if expected and expected not in manifests:
        raise ValueError(f"Expected manifest {expected} was missing")
    return {
        "manifests": sorted(manifests),
        "verified_blobs": len(verified),
        "verified_bytes": sum(verified.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="OCI layout directory or tar file")
    parser.add_argument("--digest", help="Expected SHA-256 image manifest digest")
    args = parser.parse_args()
    if args.archive.is_dir():
        result = verify(lambda name: (args.archive / name).open("rb"), args.digest)
    else:
        with tarfile.open(args.archive) as archive:
            result = verify(archive.extractfile, args.digest)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
