# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

"""Materialize the exact build-tool wheels and emit offline requirements."""

import argparse
import hashlib
import urllib.request
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    requirements = []
    for row in args.lock.read_text(encoding="utf-8").splitlines():
        name, _, url, sha_arg = row.split()
        expected = sha_arg.removeprefix("--hash=sha256:")
        wheel = cache / url.rsplit("/", 1)[1]
        if wheel.is_file():
            actual = hashlib.sha256(wheel.read_bytes()).hexdigest()
        elif args.offline:
            raise SystemExit(f"Missing archived wheel {wheel.name}")
        else:
            with urllib.request.urlopen(url, timeout=120) as response:
                content = response.read()
            actual = hashlib.sha256(content).hexdigest()
            if actual == expected:
                temporary = wheel.with_suffix(".tmp")
                temporary.write_bytes(content)
                temporary.replace(wheel)
        if actual != expected:
            raise SystemExit(f"SHA-256 mismatch for {wheel.name}")
        requirements.append(f"{name} @ {wheel.as_uri()} {sha_arg}")
    (cache / "local-requirements.txt").write_text(
        "\n".join(requirements) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
