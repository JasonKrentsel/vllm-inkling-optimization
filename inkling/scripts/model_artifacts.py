#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project
"""Fetch or verify the exact model files listed in the Inkling manifest."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

MANIFEST = (
    Path(__file__).resolve().parents[1] / "reproducibility" / "model-manifest.json"
)
CHUNK_SIZE = 4 * 1024 * 1024


def matches(path, artifact):
    if not path.is_file() or path.stat().st_size != artifact["size"]:
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == artifact["sha256"]


def download(url, path, artifact):
    path.parent.mkdir(parents=True, exist_ok=True)
    sha256 = hashlib.sha256()
    size = 0
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".partial-") as staging:
        temporary = Path(staging) / path.name
        with temporary.open("wb") as output, urlopen(url, timeout=90) as response:
            while block := response.read(CHUNK_SIZE):
                size += len(block)
                if size > artifact["size"]:
                    raise ValueError(f"Download exceeds expected size for {path}")
                sha256.update(block)
                output.write(block)
            if size != artifact["size"] or sha256.hexdigest() != artifact["sha256"]:
                raise ValueError(f"Download size or SHA-256 mismatch for {path}")
            output.flush()
            os.fsync(output.fileno())
        temporary.chmod(0o644)
        temporary.replace(path)


def fetch_model_file(model, path, artifact, url):
    # Use the Hub's resumable Xet transport for large artifacts when installed.
    if artifact["size"] >= 512 * 1024 * 1024:
        try:
            from huggingface_hub import hf_hub_download
        except ImportError:
            pass
        else:
            staging = path.parent / ".downloads"
            source = Path(
                hf_hub_download(
                    model["repository"],
                    artifact["path"],
                    revision=model["revision"],
                    local_dir=staging,
                )
            )
            try:
                if not matches(source, artifact):
                    if matches(path, artifact):
                        return
                    raise ValueError(f"Hub download size or SHA-256 mismatch: {path}")
                source.replace(path)
            except FileNotFoundError:
                if not matches(path, artifact):
                    raise
            return
    download(url, path, artifact)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fetch", "verify", "path"))
    parser.add_argument("--root", type=Path, default=Path(".inkling-models"))
    parser.add_argument("--role", choices=("all", "target", "draft"), default="all")
    args = parser.parse_args()
    if args.action == "path" and args.role == "all":
        parser.error("path requires --role target or --role draft")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest["schema_version"] != 1:
        parser.error("unrecognized model manifest version")
    for model in manifest["models"]:
        if args.role not in ("all", model["role"]):
            continue
        model_name = model["repository"].split("/")[-1]
        directory = args.root.resolve() / model_name / model["revision"]
        if args.action == "path":
            print(directory)
            continue

        for artifact in model["files"]:
            path = directory / artifact["path"]
            if matches(path, artifact):
                continue
            if args.action == "verify":
                raise ValueError(f"Missing file or SHA-256 mismatch: {path}")
            base = (
                f"{manifest['source']}/{model['repository']}"
                f"/resolve/{model['revision']}"
            )
            url = f"{base}/{quote(artifact['path'])}"
            print(f"Fetching {model['role']} {artifact['path']}", file=sys.stderr)
            fetch_model_file(model, path, artifact, url)
        print(f"Verified {model['role']} model at {directory}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"Model artifacts: {error}")
