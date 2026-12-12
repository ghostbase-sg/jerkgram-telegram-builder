#!/bin/bash
# Called in the foreground to install a sampler for the current step shell.
set -eu
parent=$PPID
phase=$1
(
    while kill -0 "$parent" 2>/dev/null; do
        printf '%s %s ' "$(date -u +%FT%TZ)" "$phase"
        df -k "$RUNNER_TEMP" | tail -1
        sleep 10
    done
) </dev/null >> artifacts/phase1/disk.log 2>&1 &
