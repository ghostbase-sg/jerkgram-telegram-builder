# Winter device builds · full AC/CAS transfer

The Winter workflow keeps the original build flags, SHA pins, RAW and native checks.
There is no dependency on a second local archive during publication. After Bazel
shutdown, winter_cache.py hashes every regular file in ac and cas. The pinned
upload-artifact action reads both trees and winter-cache.json directly into one
streamed ZIP. No links, filters, partial snapshots, eviction or build cleanup.
The index includes each path, length, CRC32, SHA-256 and original mtime in ns.

## Creating and inheriting a snapshot

1. Integrate the infrastructure commit into the next approved Winter candidate.
   Keep the unique manual branch gate and update the normal release pins for that
   candidate. The existing Build 206 workflow is a template, not a pending rebuild.
2. First use the existing pinned Build 205 producer if still available. Keep the
   204 fallback explicit. Both use the unchanged v1 installer and limits.
3. Require a successful compile, baseline-receipt and workflow. The receipt job
   reads the ZIP directory and inventory via byte ranges and checks the index hash
   from the producer, exact membership, sizes and CRC records. It saves the small
   winter-seed.json in the job summary and a separate artifact.
4. Review the successful run and pin that exact JSON as
   patches/settings2-13.5/winter-seed.json in the successor. Select pinned-v2.
   No user-supplied artifact URLs or implicit latest selection. Preserve the
   installer hash. Changes to the v2 installer require deliberate revalidation.
5. The consumer verifies producer identity, toolchain namespace, attempt, successful
   jobs and steps, expiration, artifact digest and the complete ZIP before extracting.
   It verifies every file against the index, then renames a fresh staging directory
   on the same filesystem. The temporary ZIP is released on exit. A failure never
   selects a partial cache or silently starts cold.

## Budgets and diagnostics

v2 accepts at most 32 GiB of files, 250000 files, a 64 MiB index and a 20 GiB ZIP.
Publication requires space for the index and a 2 GiB reserve. Restore needs the
downloaded ZIP plus all files, allocation overhead and reserve before compilation.
Inspect phase1/disk.log (sampled free blocks), cache-restored-kib.txt,
cache-final-kib.txt, metrics.json and the receipt before adjusting budgets.
These bounds do not guarantee that any runner has enough space.
The consumer checks the full payload SHA-256. A central-directory receipt alone
is not an end-to-end restore test. A v1 backup on a local disk needs an authorized
transfer to a compatible runner if its original artifact expires.

Run python3 -B tests/test_winter_cache.py and
python3 -B tests/test_settings2_phase1_pipeline.py for offline regressions.
