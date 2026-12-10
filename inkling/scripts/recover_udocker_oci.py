#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Finish a uDocker 1.3.17 import interrupted by a repeated OCI layer."""

import argparse
import hashlib
import json
import os
import re
import tarfile
import tempfile
from pathlib import Path

SHA256 = re.compile(r"sha256:([a-f0-9]{64})")
LOCAL_TAG = re.compile(r"[a-zA-Z0-9_-]+:[a-zA-Z0-9_][a-zA-Z0-9_.-]*")
CHUNK_SIZE = 4 * 1024 * 1024


def digest_hex(digest):
    match = SHA256.fullmatch(digest)
    if match is None:
        raise ValueError(f"Expected a SHA-256 descriptor, got {digest!r}")
    return match[1]


def open_blob(archive, descriptor):
    digest = digest_hex(descriptor["digest"])
    entry = archive.getmember(f"blobs/sha256/{digest}")
    if not entry.isfile() or entry.size != descriptor["size"]:
        raise ValueError(f"Unexpected archive member type or size for {digest}")
    return archive.extractfile(entry)


def verify_file(path, descriptor):
    with path.open("rb") as blob:
        if path.stat().st_size != descriptor["size"] or hashlib.file_digest(
            blob, "sha256"
        ).hexdigest() != digest_hex(descriptor["digest"]):
            raise ValueError(f"Size or SHA-256 mismatch for {path}")


def restore_blob(archive, descriptor, path):
    if path.exists():
        verify_file(path, descriptor)
        return

    sha256 = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".inkling-") as staging:
        temp = Path(staging) / path.name
        with open_blob(archive, descriptor) as blob, temp.open("wb") as output:
            while block := blob.read(CHUNK_SIZE):
                sha256.update(block)
                output.write(block)
        if temp.stat().st_size != descriptor[
            "size"
        ] or sha256.hexdigest() != digest_hex(descriptor["digest"]):
            raise ValueError(f"Size or SHA-256 mismatch for archive member {path.name}")
        temp.replace(path)


def recover(archive_path, store, local_tag, manifest_digest):
    if LOCAL_TAG.fullmatch(local_tag) is None:
        raise ValueError("Use the generated uDocker repository name and tag")
    repository, tag = local_tag.split(":")
    tag_dir = store / "repos" / repository / tag
    if not all(
        (tag_dir / entry).is_file() for entry in ("TAG", "v1", "container.json")
    ):
        raise ValueError(f"Expected a partially imported uDocker v1 tag at {tag_dir}")

    with tarfile.open(archive_path, "r:") as archive:
        index = json.load(archive.extractfile("index.json"))
        manifest_descriptor = next(
            (item for item in index["manifests"] if item["digest"] == manifest_digest),
            None,
        )
        if manifest_descriptor is None:
            raise ValueError(f"OCI index has no image manifest {manifest_digest}")
        with open_blob(archive, manifest_descriptor) as payload:
            content = payload.read()
        if hashlib.sha256(content).hexdigest() != digest_hex(manifest_digest):
            raise ValueError("OCI manifest SHA-256 mismatch")
        manifest = json.loads(content)
        config_path = tag_dir / "container.json"
        verify_file(config_path, manifest["config"])

        layers = manifest["layers"]
        layer_ids = [digest_hex(layer["digest"]) for layer in layers]
        if not layers or len(set(layer_ids)) == len(layers):
            raise ValueError("Expected an image manifest with repeated layer digests")
        ancestry = list(reversed(layer_ids))
        ancestry_path = tag_dir / "ancestry"
        if (
            ancestry_path.exists()
            and json.loads(ancestry_path.read_bytes()) != ancestry
        ):
            raise ValueError(f"Existing uDocker ancestry differs at {ancestry_path}")

        unique_layers = {}
        for name, descriptor in zip(layer_ids, layers, strict=True):
            previous = unique_layers.setdefault(name, descriptor)
            if previous["size"] != descriptor["size"]:
                raise ValueError(f"Conflicting OCI sizes for repeated layer {name}")
        for name, descriptor in unique_layers.items():
            blob_path = store / "layers" / f"{name}.layer"
            layer_link = tag_dir / blob_path.name
            print(f"Verifying layer {descriptor['digest']}", flush=True)
            restore_blob(archive, descriptor, blob_path)
            if os.path.lexists(layer_link):
                if not layer_link.samefile(blob_path):
                    raise ValueError(f"Unexpected layer link at {layer_link}")
            else:
                layer_link.symlink_to(os.path.relpath(blob_path, tag_dir))

    if not ancestry_path.exists():
        with tempfile.TemporaryDirectory(dir=tag_dir, prefix=".inkling-") as staging:
            temp = Path(staging) / "ancestry"
            temp.write_text(json.dumps(ancestry) + "\n", encoding="utf-8")
            temp.replace(ancestry_path)
    print(
        f"Recovered {local_tag}: {len(layers)} layer entries "
        f"({len(unique_layers)} blobs)"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Uncompressed Docker save archive")
    parser.add_argument("udocker_dir", type=Path, help="uDocker store directory")
    parser.add_argument(
        "tag", help="Generated repository name and tag shown by uDocker"
    )
    parser.add_argument("manifest_digest", help="Full OCI image manifest SHA-256")
    args = parser.parse_args()
    try:
        recover(
            args.archive, args.udocker_dir.resolve(), args.tag, args.manifest_digest
        )
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"uDocker OCI recovery: {error}\n")


if __name__ == "__main__":
    main()
