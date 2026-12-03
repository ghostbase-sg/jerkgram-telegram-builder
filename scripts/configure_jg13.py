#!/usr/bin/env python3
"""Configure release identity without modifying pinned upstream versions.json."""
from pathlib import Path
import json
import shutil
import apply_jerkgram_build124_telegram_api_credentials1 as credentials
import os
from configure_jg13_release_ui import apply_release_ui
from materialize_jg13_premium_icons import apply_icons
from materialize_jg13_download_boost import apply_boost
from materialize_jg13_sponsored import apply_sponsored
from materialize_jg13_profile_capture import apply_profile_capture
from materialize_jg13_stars_gift import apply_stars_gift
from materialize_jg13_history_backend import apply_backend
from materialize_jg131_ui_repair import apply_ui_repair
from materialize_jg131_ui_type_compat import apply_ui_types
from jg131_final_stages import apply_final_stages

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "work/swiftgram-src"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"Expected one exact identity owner: {old}")
    return text.replace(old, new, 1)


def configure_build_inputs(source, config, *, api=None):
    dst = source / "build-input/configuration-repository"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(source / "build-system/example-configuration", dst)
    (dst / "MODULE.bazel").write_text('module(name = "build_configuration", version = "0.0.0")\n')
    p = dst / "variables.bzl"
    text = p.read_text()
    text = replace_once(text, 'telegram_bundle_id = "ph.telegra.Telegraph"', f'telegram_bundle_id = "{config["bundle_id"]}"')
    text += '\ntelegram_bazel_path = "."\ntelegram_use_xcode_managed_codesigning = False\n'
    if api is None:
        api = (os.environ.get("JERKGRAM_TELEGRAM_API_ID", ""), os.environ.get("JERKGRAM_TELEGRAM_API_HASH", ""))
    text = credentials.patch_variables(text, *api)
    p.write_text(text)


def main():
    config = json.loads((ROOT / "jerkgram-migration.json").read_text())
    from jg132_baseline import enabled, apply_range
    baseline132 = enabled()
    if baseline132:
        apply_range(SOURCE, 9, 18)
        if "--previous-contracts-only" not in __import__("sys").argv:
            apply_range(SOURCE, 19, 24)
    else:
        apply_release_ui(SOURCE)
        apply_icons(SOURCE)
        apply_boost(SOURCE)
        apply_sponsored(SOURCE)
        apply_profile_capture(SOURCE)
        apply_stars_gift(SOURCE)
        apply_backend(SOURCE)
        apply_ui_repair(SOURCE)
        apply_ui_types(SOURCE)
        if "--previous-contracts-only" not in __import__("sys").argv:
            apply_final_stages(SOURCE)
        p = SOURCE / "submodules/TelegramPresentationData/Sources/JerkgramStrings.swift"
        text = p.read_text()
        for key, old, value in [
            ("displayVersion", "1.0.2", config["product_display_version"]),
            ("technicalVersion", "1.0.2", config["product_technical_version"]),
            ("build", "138", str(config["build_number"])),
            ("telegramBase", "12.9.2", config["upstream_new_version"]),
        ]:
            text = replace_once(text, f'public static let {key} = "{old}"', f'public static let {key} = "{value}"')
        p.write_text(text)
    configure_build_inputs(SOURCE, config)
    if not baseline132:
        # Generated VersionInfoPlist is the actual owner for both app and extension versions.
        p = SOURCE / "Telegram/BUILD"
        text = p.read_text()
        text = replace_once(text, '<string>$$version</string>', f'<string>{config["bundle_short_version"]}</string>')
        p.write_text(text)
    print(f'Configured Jerkgram {config["product_display_version"]} / Build{config["build_number"]}')


if __name__ == "__main__":
    main()
