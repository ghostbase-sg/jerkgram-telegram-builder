#!/usr/bin/env python3
"""Package the compiled source app using the two audited Stable sideload assets."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import jerkgram_finalize_build126_keychain_package1 as keychain
import jerkgram_finalize_build128_file_picker_package1 as picker

ROOT = Path(__file__).resolve().parents[1]
PERFORMANCE_BUNDLE_ID = "com.jerkgram.ios.next"
PACKAGED_API_HASH_KEY = "JerkgramTelegramAPIHash"
EXTENSIONS = {
    "BroadcastUploadExtension.appex": "BroadcastUpload",
    "IntentsExtension.appex": "SiriIntents",
    "NotificationContentExtension.appex": "NotificationContent",
    "NotificationServiceExtensionv1.appex": "NotificationService",
    "ShareExtension.appex": "Share",
    "WidgetExtension.appex": "Widget",
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def valid_api_hash(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{32}", value) is not None and value != "0" * 32


def sha256_file(path):
    """Hash large IPA files without retaining their full contents in memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def verify(ipa, config, expected_api_hash=None):
    with zipfile.ZipFile(ipa) as z:
        mains = [n for n in z.namelist() if n.startswith("Payload/") and n.endswith(".app/Info.plist") and n.count("/") == 2]
        require(len(mains) == 1, "Expected one main app")
        app = mains[0].removesuffix("Info.plist")
        main = plistlib.loads(z.read(mains[0]))
        require(main["CFBundleIdentifier"] == config["bundle_id"], "Wrong main Bundle ID")
        require(main["CFBundleDisplayName"] == config["display_name"], "Wrong branding")
        schemes = [scheme for entry in main.get("CFBundleURLTypes", []) for scheme in entry.get("CFBundleURLSchemes", [])]
        require(schemes == [config["url_scheme"]], "Unexpected URL registration")
        infos = {n.split("/")[-2]: n for n in z.namelist() if n.startswith(app + "PlugIns/") and n.endswith(".appex/Info.plist") and n.count("/") == 4}
        require(set(infos) == set(EXTENSIONS), "Stable extension topology lost")
        for name, suffix in EXTENSIONS.items():
            require(plistlib.loads(z.read(infos[name]))["CFBundleIdentifier"] == config["bundle_id"] + "." + suffix, "Wrong extension identity: " + name)
        for name in mains + list(infos.values()):
            p = plistlib.loads(z.read(name))
            require(p["CFBundleVersion"] == str(config["build_number"]), "Wrong build: " + name)
            require(p["CFBundleShortVersionString"] == config["bundle_short_version"], "Wrong version: " + name)
            if config["bundle_id"] == PERFORMANCE_BUNDLE_ID:
                api_hash = p.get(PACKAGED_API_HASH_KEY)
                require(valid_api_hash(api_hash) and api_hash == main.get(PACKAGED_API_HASH_KEY)
                        and (expected_api_hash is None or api_hash == expected_api_hash),
                        "Missing or inconsistent packaged API configuration: " + name)
        for name, expected in [("sideloadKeychainFix.dylib", keychain.EXPECTED_SHA256), ("FilePickerFix.dylib", picker.FILE_PICKER_SHA256)]:
            require(hashlib.sha256(z.read(app + "Frameworks/" + name)).hexdigest() == expected, "Stable asset hash mismatch: " + name)
        require(main.get("CFBundleIcons", {}).get("CFBundlePrimaryIcon", {}).get("CFBundleIconName") == "JerkgramGlassReveal", "Primary Jerkgram icon lost")


def preserve_raw_ipa(compiled, out, artifact_name, config):
    raw = out / (artifact_name + "-RAW-UNVERIFIED.ipa")
    shutil.copy2(Path(compiled), raw)
    raw_report = dict(config, ci_run_id=os.environ.get("GITHUB_RUN_ID"), ci_commit=os.environ.get("GITHUB_SHA"), ipa=raw.name, ipa_sha256=sha256_file(raw), status="RAW COMPILED IPA; PACKAGING AND VERIFICATION NOT PASSED")
    raw.with_suffix(".json").write_text(json.dumps(raw_report, indent=2) + "\n")
    return raw


def main():
    config = json.loads((ROOT / "jerkgram-migration.json").read_text())
    api_hash = None
    if config["bundle_id"] == PERFORMANCE_BUNDLE_ID:
        api_hash = os.environ.get("JERKGRAM_TELEGRAM_API_HASH", "").strip().lower()
        require(valid_api_hash(api_hash), "Missing or invalid Jerkgram Next packaging API configuration")
    out = ROOT / "artifacts"
    out.mkdir(exist_ok=True)
    artifact_name = f'Jerkgram-{config["product_version"]}-Build{config["build_number"]}'
    if config.get('artifact_suffix'):
        artifact_name += '-' + config['artifact_suffix']
    ipa = out / (artifact_name + ".ipa")
    # Keep an untouched compiled archive before any packaging mutates the candidate.
    # Recovery is diagnostic only: it never bypasses verify() or marks a release valid.
    raw = preserve_raw_ipa(Path(sys.argv[1]), out, artifact_name, config)
    shutil.copy2(raw, ipa)
    # Same asset hashes and main-app-only packaging as the proven Build138.
    keychain.package_ipa(ipa)
    picker.package_file_picker(ipa)
    with tempfile.TemporaryDirectory(prefix="jg13-package-") as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(ipa) as z:
            infos = z.infolist()
            z.extractall(root)
        app = next((root / "Payload").glob("*.app"))
        bundles = [app] + list((app / "PlugIns").glob("*.appex"))
        require(len(bundles) == 7, "Unexpected main/extension topology")
        for bundle in bundles:
            p = bundle / "Info.plist"
            data = plistlib.loads(p.read_bytes())
            require(data["CFBundleVersion"] == str(config["build_number"]), "Build was not set by source pipeline")
            require(data["CFBundleShortVersionString"] == config["bundle_short_version"], "Bundle version was not set by source pipeline")
            if bundle == app:
                data["CFBundleName"] = data["CFBundleDisplayName"] = config["display_name"]
            if api_hash is not None:
                data[PACKAGED_API_HASH_KEY] = api_hash
            p.write_bytes(plistlib.dumps(data, fmt=plistlib.FMT_BINARY, sort_keys=False))
            (bundle / "embedded.mobileprovision").unlink(missing_ok=True)
            shutil.rmtree(bundle / "_CodeSignature", ignore_errors=True)
            entitlements = {
                "application-identifier": "C67CF9S4VU." + data["CFBundleIdentifier"],
                "com.apple.security.application-groups": ["group." + config["bundle_id"]],
                "get-task-allow": False,
            }
            if bundle == app or bundle.name in {"BroadcastUploadExtension.appex", "IntentsExtension.appex", "WidgetExtension.appex"}:
                entitlements["com.apple.developer.team-identifier"] = "C67CF9S4VU"
                entitlements["keychain-access-groups"] = ["C67CF9S4VU." + config["bundle_id"], "com.apple.token"]
            if bundle == app:
                entitlements["aps-environment"] = "production"
            ep = root / (bundle.name + ".entitlements.plist")
            ep.write_bytes(plistlib.dumps(entitlements))
            subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", "--generate-entitlement-der", "--entitlements", str(ep), str(bundle / data["CFBundleExecutable"])], check=True)
        replacement = ipa.with_suffix(".tmp")
        with zipfile.ZipFile(replacement, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for p in (root / "Payload").rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(root).as_posix())
        replacement.replace(ipa)
    verify(ipa, config, expected_api_hash=api_hash)
    report = dict(config, ci_run_id=os.environ.get("GITHUB_RUN_ID"), ci_commit=os.environ.get("GITHUB_SHA"), ipa=ipa.name, ipa_sha256=sha256_file(ipa), status="COMPILED, NOT RUNTIME TESTED")
    (out / (artifact_name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
    print("IPA metadata VERIFIED; COMPILED, NOT RUNTIME TESTED")


if __name__ == "__main__":
    main()
