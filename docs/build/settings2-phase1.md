# Settings 2 · Phase 1 pilot

The pilot branch is `infra/settings2-phase1-pilot`. It starts at the accepted Telegram 13.5 Build190 source projection. The exercise keeps the app and six extensions on the existing arm64 optimized configuration. The Watch app is disabled in the original build and in the pilot. The synthetic input uses the approved public API ID, with a zero hash. The existing verify step compares all 401 upstream/source owners and reverses the narrowly scoped API transport overlay before checking its source hash.

The compile job runs the existing native checks. It checks the original compatibility selector and the configured full-app closure before one release build. It persists the full public action cache after a compiler failure as well as a success. The separate package job takes a successful job's RAW by repository, commit, run, attempt and checksum, then injects the production API hash into the app and each extension plist. Existing sideload assets, entitlements and IPA verifiers still run. The old compatibility workflow remains available until the pilot establishes configured coverage.

## Running and retrying the pilot

- A push to the pilot branch runs the requested single compile and package jobs. A second attempt of the same run uses a distinct archive key and RAW artifact name, restoring from the preceding successful cache archive.
- After a packaging failure, use GitHub's rerun-failed-jobs operation to reuse the successful compile job and its RAW. The standalone package workflow accepts a run and attempt explicitly once registered on the default branch. Each package job authenticates the source through the GitHub Jobs/Runs API.
- Read `metrics.json`, `compatibility.json`, `bazel.profile.gz`, the compact `spawn.zst` and GitHub Jobs API timings. Convert the compact log with Bazel 9.2.0's `//src/tools/execlog:converter --input compact:spawn.zst --output json:spawn.json`; compare equivalent output paths and digests before interpreting misses. `profile_report.py` summarizes the critical actions and worker counters. Head-to-head comparisons require the same compiled target and runner toolchain.

## Shared cache boundary

A persistent local bazel-remote instance is behind the HTTPS gateway in `tools/jg-build/cache-gateway`. The client CA approves TLS. The exact leaf certificate selects reader or writer permissions. The reverse proxy exposes only AC/CAS paths, rejects state-changing methods for readers and forwards to an unreachable loopback backend. The backend validates CAS digests and AC result format. Signing secrets and actual app configuration are available in package only, which has no cache steps. Certificates for the gateway and client roles are stored outside the checkout and client credentials are outside the server container.

The local service is a candidate for use over a reachable authenticated private route. The existing hosted Mac pilot uses GitHub Actions disk-cache persistence until that route exists. Write permission should be issued solely to reviewed public build jobs. Separate trust domains require separate physical storage or an independently controlled endpoint.

## Version control

The version lock records SHA-256 for the shared compiler launcher and evidence tools. Consumers compare their files with the lock and the checker from an immutable, trusted infra commit. A repository ruleset can require the version/contract job on release refs. A lock stored and edited alongside scripts proves integrity against its named version. The externally pinned required check enforces adoption after rollout. Local compile/package pilot work stays on its private development branch while production worktrees are held by another claim.
