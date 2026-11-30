# Analytics v3 delivery — owner-authorized Build188 change

Owner requested enabling telemetry on2026-11-30. Confirmed exact source gate `JerkgramAnalyticsV3.productionTransportEnabled=false` disables both core delivery and the transport even when the existing Statistics preference is ON.

New independent guarded successor stage changes that constant to true, exactly one line. Historical payload/materializer/verifier remain immutable and describe the historical predecessor as OFF; reverse verification reconstructs that predecessor. That message is not the final candidate delivery state.

The existing `jerkgram.telemetry.anonymous.enabled` preference remains authoritative: absent means ON as before; explicit OFF remains OFF. Bridge and stored revocation behavior are parent-hash protected. No forced reset or migration of consent/preferences, installation ID, queued data, endpoint, payload fields, retry/batching, or legacy v1 implementation. Existing production endpoint remains `https://jerkgram-telemetry.cronusk1809.workers.dev/v3/events`.

Final combined native check now compiles the actual enabled final source and executes the existing core fixture (injected transport only), plus an assertion that final production delivery is ON. Existing fixture exercises enabled delivery, disable/re-enable, cancellation, revocation failure, retry and batching. It does not submit synthetic statistics to production. macOS execution and server receipt for188 are pending; no claim of actual device/server delivery.
