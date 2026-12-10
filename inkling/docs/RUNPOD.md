# Verify an image inside a RunPod GPU pod

RunPod launches container images through its managed runtime. A GPU pod can
pull a custom image by digest from an accessible registry. The tested pod
denied both user and mount namespace creation and had no Docker or Podman
socket. Those permissions rule out a nested Podman or Docker daemon.
[RunPod custom images](https://www.runpod.io/product/cloud-gpus)

For an existing pod without registry access, uDocker 1.3.17 in P2 mode ran a
Docker image built on a separate host. The image archive travelled over
RunPod's encrypted `runpodctl` file transfer, and the receiver verified its
SHA-256 before import. Its entrypoint identified the RTX PRO 6000 Blackwell
Server Edition, 97,887 MiB, and NVIDIA driver `595.112.07`.
An `sm_120` CUDA kernel launched inside the imported image, reported compute
capability 12.0, and returned the expected value `42`. The probe archive's
SHA-256 was `8a70c2b444d45eee07967967f34a0c874e24fdd371e6810863db9bb00971e4f0`.

## Transfer and smoke-test an image

1. Build the image on a Docker host. Export it with `docker image save` and
   record the archive SHA-256.
2. Start `runpodctl send <archive>` on the build host. Run
   `runpodctl receive <one-time-code>` in the pod and verify the archive hash
   before loading it. RunPod's CLI supports this transfer without an API key.
   [RunPod file transfer](https://github.com/runpod/runpodctl#file-transfer)
3. Use `udocker load -i <archive>` and then `udocker images` to obtain the
   repository name. The tested version assigned a generated repository name
   to the Docker archive while retaining its tag.
4. Run `udocker create --name=inkling-test <loaded-name:tag>`,
   `udocker setup --execmode=P2 inkling-test`, and
   `udocker setup --nvidia inkling-test`. Start the image with
   `udocker run`, passing the model and cache locations as volumes.
   If uDocker reports an existing NVIDIA installation in this container,
   use `udocker setup --force --nvidia inkling-test` to refresh its driver
   files from the host.
   The CLI accepts `--allow-root` before the subcommand when the outer pod
   runs as UID 0. [uDocker GPU and execution modes](https://indigo-dc.github.io/udocker/user_manual.html#327-setup)

### Recover a partial uDocker 1.3.17 import

An image may reference the same OCI layer digest more than once. uDocker
1.3.17 moves the extracted blob into its store on the first occurrence.
When it reaches the same digest again, it can return `[]` without writing
the image's layer order. The partially loaded generated repository and tag
remain in the store.

Wait for `udocker load` to finish. Use the already verified, uncompressed
Docker save archive, the same uDocker store, and the generated repository and
tag from `udocker images`. Supply the OCI image manifest digest from the
relevant descriptor in the archive's `index.json`. The manifest digest and the
SHA-256 of the archive file identify different artifacts.

```sh
python3 inkling/scripts/recover_udocker_oci.py \
  /path/to/inkling-vllm-sm120.tar "$UDOCKER_DIR" \
  GENERATED_REPOSITORY:TAG sha256:MANIFEST_DIGEST
```

The recovery verifies the manifest, the imported image config, and the
SHA-256 of each layer. It restores only missing blobs from the archive and
retains repeated references in their original order. After recovery, use
the generated name with `udocker create` and continue with the P2 and NVIDIA
setup in step 4. Keep enough free disk for the missing blobs and the
container filesystem created by uDocker.

### Expose the P2 CUDA library paths

Use the archived model store documented in [REPRODUCIBILITY.md](REPRODUCIBILITY.md).
The P2 launch needs an explicit CUDA driver directory for Triton's first
vision kernel. The path aliases let libraries using `/proc/self/maps`
reopen the host paths recorded by PRoot. Resolve those aliases for your
created container.

```sh
container=inkling-test
root=$(readlink -f "$UDOCKER_DIR/containers/$container/ROOT")
packages="$root/usr/local/lib/python3.14/dist-packages"
driver="$root/usr/lib/x86_64-linux-gnu"
models=/workspace/verified-models
cache=/workspace/inkling-cache
mkdir -p "$cache"
udocker --allow-root run \
  --volume="$models:/models" --volume="$cache:/cache" --volume=/dev/shm:/dev/shm \
  --volume="$packages:$packages" --volume="$driver:$driver" \
  --env=TRITON_LIBCUDA_PATH=/usr/lib/x86_64-linux-gnu \
  --env=INKLING_OFFLINE=1 --env=INKLING_SPEC_METHOD=dspark \
  --env=VLLM_CACHE_ROOT=/cache/vllm --env=TRITON_CACHE_DIR=/cache/triton \
  --env=TORCHINDUCTOR_CACHE_DIR=/cache/torchinductor "$container"
```

Set `INKLING_SPEC_METHOD=dflash2` to use the pinned DFlash2 draft. Keep the
test port private on RunPod. The Compose deployment binds its published
port to loopback by default.

The full Docker-built serving image ran through this procedure. DSpark and
DFlash2 each passed all 13 strict vision and API checks and retrieved both
clues from a 261,084-token prompt. Both accepted draft tokens on the isolated
image test. [Exact image results](BENCHMARKS.md#exact-image-on-the-rtx-pro-6000)

Docker Compose startup, Docker networking, restart policy, and volume
orchestration require a Docker host. Performance comparisons in the
benchmark report use the native RunPod runtime.

The same single-device Compose reservation passed a CUDA image probe on the
independent Docker host. That host has an RTX 4090, so the inference tests
use the RTX PRO 6000 in RunPod.
