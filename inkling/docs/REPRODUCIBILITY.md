# Inkling build and artifact preservation

The source base is vLLM v0.35.0 at [`4cc0dd4cb95e7cbe783e2532778520cfda95b914`](https://github.com/vllm-project/vllm/commit/4cc0dd4cb95e7cbe783e2532778520cfda95b914). The Dockerfile targets Linux AMD64 and compiles from the local vLLM tree for SM120. The pinned base supplies CUDA, the compiler, the OS packages, and the Python runtime dependencies. The runtime stage removes the base image's vLLM package and installs the wheel built from this checkout. Rust frontend compilation is optional and serves no role in the Python OpenAI endpoint.

The [artifact manifest](../reproducibility/artifact-manifest.json) links exact Python build wheels, CUDA source archives, and both model snapshots. The build uses archive paths for CMake dependencies and executes compilation with networking disabled. Shell access to a registry is needed to retrieve the base image unless it is already present in an accessible archive or registry.

## Preserve dependencies under your control

1. Copy the AMD64 base image digest to a private registry or archive with a digest-preserving tool. With Skopeo, a directory transport preserves the Docker manifest and its layers.

   ```sh
   skopeo copy --preserve-digests \
     docker://docker.io/vllm/vllm-openai@sha256:2bc6605febd23ee04e059289f098f85346c403fb43c674df16279ed1aeb7d9ff \
     dir:/path/to/inkling-image-archive
   sha256sum /path/to/inkling-image-archive/manifest.json
   ```

   Verify this SHA-256 against the AMD64 image reference in the artifact manifest. Restore with `skopeo copy --preserve-digests dir:/path/to/inkling-image-archive docker://registry.example/inkling-base:archive`.

   Regctl can also preserve the original manifest in an OCI layout. The
   verifier checks the original manifest digest and every referenced blob.

   ```sh
   regctl image copy \
     docker.io/vllm/vllm-openai@sha256:2bc6605febd23ee04e059289f098f85346c403fb43c674df16279ed1aeb7d9ff \
     ocidir:///path/to/inkling-base:amd64
   python inkling/scripts/verify_oci.py /path/to/inkling-base \
     --digest sha256:2bc6605febd23ee04e059289f098f85346c403fb43c674df16279ed1aeb7d9ff
   ```

   Restore the saved Regctl layout to your registry with
   `regctl image copy ocidir:///path/to/inkling-base:amd64 registry.example/inkling-base:archive`.
   Use the verified manifest digest for the resulting registry reference.
2. Download the hash-verified source archives, wheels, and model files to a local archive or object store you control.

   ```sh
   python inkling/scripts/fetch_build_sources.py --cache inkling-build-archives/sources
   python inkling/scripts/build_wheelhouse.py --lock inkling/reproducibility/build-wheel-lock.txt --cache inkling-build-archives/wheels
   sh inkling/scripts/build_system_headers.sh inkling/reproducibility/build-system-lock.txt inkling-build-archives/system /tmp/inkling-build-headers
   python inkling/scripts/model_artifacts.py fetch --root /path/to/model-archive --role all
   ```

   The serving image includes the Hub's resumable transfer client. On an archival host, `huggingface-hub==2.6.0` with `hf-xet==1.8.2` enables the same transport for large files. Offline verification needs only Python.

3. Preserve the fork and release results with the artifacts. Keep the Git SHA and output image manifest for each verified build. Saving model data requires roughly 21 GB. Synthetic workload fixtures live with the benchmark scripts.
4. Restore archived wheels, sources, and development-header packages into the same Compose build-context directories and set `INKLING_OFFLINE_BUILD=1`. Restore the base manifest and layers to your registry. Set `INKLING_BASE_IMAGE` to its digest reference if using a different registry. A fully disconnected build also needs the base image in a registry reachable by the local builder. Retain the original manifest digest or verify the archived image before assigning a local transport tag.
5. Mount the archived model directory as `INKLING_MODEL_STORAGE` and set `INKLING_OFFLINE=1` for local-only startup. The launcher verifies model bytes before starting the server. Direct path overrides are useful for experiments. Use verified manifest paths for reproducible deployments.

The pins provide integrity. Long-term availability requires preserving the bytes. The registry, wheel index, and model host remain external inputs until the archive is made. The output wheel hash records a specific build and can be compared across rebuilds. GPU drivers are host inputs and may affect inference results. `runtime-packages.txt` inventories the base environment. The fork's runtime installs the source-built `0.35.0+inkling.sm120` wheel in place of the listed upstream package.

The `artifacts` stage passed on a separate GitHub checkout of
`245aabf6146ae8334fcd9cadc6358a8fb3de4556` with `--network=none` and
`INKLING_OFFLINE_BUILD=1`. The builder already had the digest-pinned base.
It verified four archived wheels, two development-header packages, and 14
archived sources. The
[base archive check](../benchmarks/results/rtx6000-2026-12-09/base-oci-verification.json)
verified the original base manifest and every referenced blob separately.
The DeepGEMM build uses two hash-verified elfutils development packages from
the Ubuntu snapshot. The versioned Ubuntu archive mirrors the same bytes, and
the build checks the pinned hashes from either location. The build extracts
the headers into a private include directory. The pinned runtime already
supplies the matching shared libraries.

## Clean-clone image and archived output

An independent GitHub checkout of
`3bf5187b7b85058894136066ced898af6601d0e2` built the Linux AMD64 image with
Docker Compose, using the compiled wheel from that checkout. The
[image export record](../benchmarks/results/rtx6000-2026-12-09/docker-image-export.json)
identifies the image config, OCI manifest, source revision, wheel SHA-256,
and compressed and uncompressed archive hashes. Set
`INKLING_SOURCE_REVISION` to the checkout's full Git SHA when building an
image you plan to preserve. The release can include later reports and
Compose profiles. The image build record tracks the source revision that
produced the archived image.

The project workspace's sibling `inkling-archive/` directory holds the
verified base OCI layout in `base-oci/`, the 14 source bundles in
`sources/`, the four build wheels in `wheels/`, the two system packages
in `system/`, the two pinned model snapshots in `models/`, and the
exported serving image in `image-final/`. Keep this directory in backed-up
storage you control to retain access if an external service removes a
dependency. The same directory holds the complete RunPod result and startup
log archive, the compiled cache archive, and their SHA-256 file.

An archive restores the exact tested image bytes. Rebuilding from pinned
inputs preserves dependency identity. Compiler output, archive timestamps,
and source checkout line endings can still affect that rebuild's bytes.

To restore the archived serving image, verify its SHA-256 against the export
record and load it on the Docker host. Use the Compose service's image name
and the root of the saved model archive.

```sh
docker image load -i /path/to/inkling-archive/image-final/inkling-vllm-sm120.tar
docker image tag inkling-vllm:sm120-3bf5187b7b85 inkling-vllm:local
INKLING_OFFLINE=1 INKLING_MODEL_STORAGE=/path/to/inkling-archive/models \
  docker compose up -d --no-build
```

## Update upstream deliberately

Keep prior verified tags. Fetch upstream explicitly and integrate onto a new branch. Reaudit CMake downloads and the dependency and model manifests before building. Run the endpoint regression suite and benchmark the resulting image on the RTX PRO 6000. Move the default branch only after the clean-clone build and validation pass.
