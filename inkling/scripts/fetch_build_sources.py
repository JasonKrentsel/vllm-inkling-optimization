#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Restore CMake sources from the commit- and SHA-256-pinned artifact cache."""

import argparse
import hashlib
import json
import shlex
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

DEFAULT_MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "reproducibility"
    / "build-source-manifest.json"
)


def local_path(value):
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or ".." in path.parts or "\\" in value:
        raise ValueError(f"Invalid manifest path: {value!r}")
    return Path(*path.parts)


def verify(path, artifact):
    if path.stat().st_size != artifact["size"]:
        raise ValueError(f"Incorrect archive size: {path}")
    with path.open("rb") as source:
        actual = hashlib.file_digest(source, "sha256").hexdigest()
    if actual != artifact["sha256"]:
        raise ValueError(f"SHA-256 mismatch: {path}")


def cached_archive(cache, artifact, offline):
    name = local_path(artifact["filename"])
    if name.name != str(name):
        raise ValueError(f"Expected an archive filename: {name}")
    target = cache / name
    if target.exists():
        verify(target, artifact)
        return target
    if offline:
        raise FileNotFoundError(f"Pinned archive missing from offline cache: {target}")

    with tempfile.TemporaryDirectory(
        prefix="inkling-download-", dir=cache
    ) as temporary:
        pending = Path(temporary) / name
        request = urllib.request.Request(
            artifact["url"], headers={"User-Agent": "inkling-vllm-build"}
        )
        with (
            urllib.request.urlopen(request, timeout=120) as response,
            pending.open("wb") as output,
        ):
            shutil.copyfileobj(response, output)
        verify(pending, artifact)
        pending.replace(target)
    return target


def extract_source(archive, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="inkling-unpack-", dir=destination.parent
    ) as temporary:
        extracted = Path(temporary)
        with tarfile.open(archive, "r:gz") as source:
            source.extractall(extracted, filter="data")
        roots = list(extracted.iterdir())
        if len(roots) != 1 or not roots[0].is_dir() or roots[0].is_symlink():
            raise ValueError(
                f"Archive must contain exactly one source directory: {archive}"
            )
        # GitHub's parent archive can contain an empty placeholder at a gitlink.
        if destination.is_dir() and not destination.is_symlink():
            destination.rmdir()
        roots[0].replace(destination)


def restore(manifest, archives, destination):
    if destination.exists():
        raise FileExistsError(
            f"Build sources destination already exists: {destination}"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="inkling-build-sources-", dir=destination.parent
    ) as temporary:
        source_root = Path(temporary) / "sources"
        source_root.mkdir()
        licenses = source_root / "licenses"
        licenses.mkdir()
        for artifact, archive in sorted(
            archives, key=lambda entry: entry[0]["destination"].count("/")
        ):
            path = local_path(artifact["destination"])
            target = source_root / path
            extract_source(archive, target)
            notice = target / "LICENSE"
            if not notice.is_file():
                notice = target / "LICENSE.txt"
            shutil.copyfile(notice, licenses / ("-".join(path.parts) + ".txt"))
            if (target / "NOTICE").is_file():
                shutil.copyfile(
                    target / "NOTICE", licenses / ("-".join(path.parts) + "-NOTICE.txt")
                )
        settings = []
        for variable, raw_path in manifest["environment"].items():
            path = local_path(raw_path)
            if not (source_root / path).is_dir():
                raise FileNotFoundError(
                    f"Required local dependency source is missing: {path}"
                )
            settings.append(f"export {variable}={shlex.quote(str(destination / path))}")
        (source_root / "build-sources.env").write_text(
            "\n".join(settings) + "\n", encoding="utf-8", newline="\n"
        )
        source_root.replace(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument(
        "--cache", type=Path, required=True, help="Directory of verified archive files"
    )
    parser.add_argument(
        "--destination", type=Path, help="New directory to assemble source trees in"
    )
    parser.add_argument(
        "--offline", action="store_true", help="Require every archive to exist locally"
    )
    args = parser.parse_args()
    with args.manifest.open(encoding="utf-8") as source:
        manifest = json.load(source)
    if manifest["schema_version"] != 1:
        raise ValueError("Unsupported source manifest schema")
    args.cache.mkdir(parents=True, exist_ok=True)
    archives = []
    for artifact in manifest["artifacts"]:
        target = cached_archive(args.cache, artifact, args.offline)
        archives.append((artifact, target))
        print(f"Verified {artifact['destination']}: {artifact['sha256']}", flush=True)
    if args.destination:
        restore(manifest, archives, args.destination.resolve())


if __name__ == "__main__":
    main()
