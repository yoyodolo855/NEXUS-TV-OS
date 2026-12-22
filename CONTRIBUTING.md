# Contributing

## Before you start

- Read the [engineering policy](docs/project/ENGINEERING_POLICY.md) (device safety, evidence, licensing) and [SECURITY.md](SECURITY.md).
- Check [PROJECT_STATUS.md](PROJECT_STATUS.md) and [ROADMAP.md](ROADMAP.md) for the current phase and open work.

## Branches and commits

- `main` is protected by review. Work on `feature/<topic>`.
- Commit messages: `<area>: <imperative summary>`, e.g. `hardware: add DRM connector collection`.
- One logical change per commit. Kernel patches follow kernel style (`git format-patch`, Signed-off-by).

## Required checks before a pull request

```sh
./tests/build/run_static_checks.sh      # syntax, read-only audit, secret scan
```

## Never commit

- Private keys, tokens, passwords, `.pem`/`.pk8`/`.x509` signing material.
- Firmware images, partition dumps, inventory archives containing serial numbers you have not reviewed.
- Proprietary binaries (rkbin, Mali, Realtek firmware, GMS).
- Full AOSP / kernel source trees (use manifests and patch series).

## Documentation

- Every hardware statement needs evidence and a confidence level.
- Every user-facing command needs: what it does, where to run it, expected output, what to do on failure.
