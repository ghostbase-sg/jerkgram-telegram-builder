# Winter device builds · full AC/CAS transfer

## Integration for 216

This is a local infrastructure delta on the final 215 Builder. Integrate it as
an ancestor of the next approved device candidate. The existing dispatch and
product identity belong to the 215 template. Update the branch, candidate,
runner guard, ancestry, tests, product pins and package identity together when
preparing 216. Retire the one-off 215 package recovery dispatch at that time.
Do not rerun 215. Keep the existing Xcode and Bazel identity and the pinned
toolchain namespace. No product files or Stable release gates are changed here.

Use pinned-v2 with the unchanged 214 receipt in patches/settings2-13.5.
The artifact is 17365544943 from successful run 50617907046. The consumer
script must match the receipt's SHA-256. scripts/winter_restore.sh reads
the original 214 installer and its two imports from the exact trusted ancestor
234c7fd8e533a1134e5ecd9b69be56ad931e47d5. The workflow pins the entire receipt
before invoking this script. A later receipt with the updated reader hash
uses the checked-out installer directly. Never replace a receipt's installer
hash to make an older seed pass. Preserve the seed until the successor is
verified. Expiration requires a separately approved transfer of the exact
saved ZIP to a compatible runner. The hosted runner cannot read local paths.

## Producer and consumer

1. The installer checks the trusted producer, successful run and steps,
   attempt, SHA, namespace, expiration, archive hash and exact inventory.
   Only the private download can release already verified tails. An offline
   copy stays read-only. Complete validation precedes the directory rename.
2. Require at least 17 GiB free after the full restore. Builds 213–215 used
   up to 13.7 GiB beyond restore. Do not select a cold or partial cache on
   failure. The initial 50 GiB floor and the toolchain safeguards still apply.
3. Upload the sealed public RAW before inventory. Stop Bazel, then hash
   every regular file in ac and cas with its size, CRC32, SHA-256 and mtime.
   The pinned action streams both trees including hidden files and the index
   directly into one Deflate level 1 ZIP. No second archive, eviction, age
   cutoff or deletion of build data. Do not remove CAS blobs by mtime.
4. Inventory and upload have individual timeouts and tolerate step failure.
   The independent baseline-receipt job stays mandatory for a successful
   workflow. It checks the immutable artifact against the producer and reads
   the ZIP directory and inventory via ranges. An error leaves the run red
   and prevents the cache becoming a trusted seed.
5. The device package job needs the completed compile job, successful RAW
   upload and matching attempt only. It also checks the run, SHA, Widget,
   seal, artifact and payload using the unchanged reusable workflow. It does
   not wait for baseline-receipt. Both jobs start after the compile job ends,
   including its bounded cache steps. This does not cover cancellation or
   loss of the runner. Release checks are unchanged.

## Limits

The 32 GiB v2 guard introduced by b7429bc was shared by prepare and inspect.
Build 214 left only 145880690 bytes of headroom. The new logical limit is
40 GiB. Keep the 20 GiB compressed limit, 250000 files, 64 MiB inventory,
2 GiB free reserve and separate v1 limits. These ceilings are validation
bounds. They do not predict actual disk availability. Review disk.log,
cache-restored-kib.txt, cache-final-kib.txt and metrics.json after each run.

## Handoff

For 216 require the full baseline artifact and separate winter-seed.json.
Check artifact ID, SHA-256, producer, index and each AC/CAS entry before
pinning the receipt in the following build. Download the original ZIP as
bytes, preserving the outer digest. Keep winter_cache.py, baseline.py and
cache_snapshot.py from the producer alongside it. The receipt alone only
checks metadata. The restore API restore(path, destination, policy) validates
the payload and preserves the original ZIP by default. Choose a fresh
destination with space for the actual uncompressed inventory and reserve.

Run the offline suites with Python 3.11+ and zstd.

    python3 -B tests/test_settings2_phase1_pipeline.py
    python3 -B tests/test_winter_cache.py
    python3 -B tests/winter/test_runner_space.py
    python3 -B tests/winter/test_candidate.py

The optional tests/winter/cache_large_probe.py uses a sparse file under
TMPDIR, reads 33.25 GiB of logical data and verifies a local ZIP64 fixture.
It is separate from the Apple workflow and does not measure network speed.
