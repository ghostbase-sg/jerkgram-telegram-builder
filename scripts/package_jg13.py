#!/usr/bin/env python3
"""Package the compiled source app; Winter loads the pinned Files image only on supported systems."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
import jerkgram_finalize_build126_keychain_package1 as keychain
import jerkgram_finalize_build128_file_picker_package1 as picker
import native_files

ROOT = Path(__file__).resolve().parents[1]
RELEASE_METADATA_KEY = "JerkgramReleaseMetadataVersion"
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


def sha256_file(path):
    """Hash large IPA files without retaining their full contents in memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def release_metadata(config):
    if not config.get("release_identity_in_plist"):
        return {}
    return {
        "JerkgramProductDisplayVersion": config["product_display_version"],
        "JerkgramProductTechnicalVersion": config["product_technical_version"],
    }


def update_release_metadata(plist, config):
    values = release_metadata(config)
    if values:
        require(type(plist.get(RELEASE_METADATA_KEY)) is int and plist[RELEASE_METADATA_KEY] == 1,
                "RAW app does not support release identity from Info.plist")
        plist.update(values)


def native_files_candidate(config):
    value = config.get("native_files_candidate", False)
    require(type(value) is bool, "Invalid native Files candidate setting")
    number = config.get("build_number")
    require(type(number) is int, "Invalid native Files build number")
    if value or number in (217, 218, 219, 220):
        require(number in (217, 218, 219, 220) and value and config.get("release_type") == "Candidate",
                "Winter 217/218/219/220 candidates require the verified native Files path")
    return value


def verify(ipa, config, packaged_api_hash=None):
    with zipfile.ZipFile(ipa) as z:
        mains = [n for n in z.namelist() if n.startswith("Payload/") and n.endswith(".app/Info.plist") and n.count("/") == 2]
        require(len(mains) == 1, "Expected one main app")
        app = mains[0].removesuffix("Info.plist")
        main = plistlib.loads(z.read(mains[0]))
        require(main["CFBundleIdentifier"] == config["bundle_id"], "Wrong main Bundle ID")
        require(main["CFBundleDisplayName"] == "Jerkgram", "Wrong branding")
        for key, value in release_metadata(config).items():
            require(main.get(key) == value, "Wrong packaged release metadata: " + key)
        infos = {n.split("/")[-2]: n for n in z.namelist() if n.startswith(app + "PlugIns/") and n.endswith(".appex/Info.plist") and n.count("/") == 4}
        require(set(infos) == set(EXTENSIONS), "Stable extension topology lost")
        for name, suffix in EXTENSIONS.items():
            require(plistlib.loads(z.read(infos[name]))["CFBundleIdentifier"] == config["bundle_id"] + "." + suffix, "Wrong extension identity: " + name)
        for name in mains + list(infos.values()):
            p = plistlib.loads(z.read(name))
            if packaged_api_hash is not None:
                require(p.get("JerkgramTelegramAPIHash") == packaged_api_hash, "Packaged API configuration mismatch")
            require(p["CFBundleVersion"] == str(config["build_number"]), "Wrong build: " + name)
            require(p["CFBundleShortVersionString"] == config["bundle_short_version"], "Wrong version: " + name)
        required_assets = [("sideloadKeychainFix.dylib", keychain.EXPECTED_SHA256)]
        if native_files_candidate(config):
            native_files.verify_ipa(ipa)
        else:
            required_assets.append(("FilePickerFix.dylib", picker.FILE_PICKER_SHA256))
        for name, expected in required_assets:
            require(hashlib.sha256(z.read(app + "Frameworks/" + name)).hexdigest() == expected, "Stable asset hash mismatch: " + name)
        require(main.get("CFBundleIcons", {}).get("CFBundlePrimaryIcon", {}).get("CFBundleIconName") == "JerkgramGlassReveal", "Primary Jerkgram icon lost")


def preserve_raw_ipa(compiled, out, artifact_name, config):
    raw = out / (artifact_name + "-RAW-UNVERIFIED.ipa")
    compiled_digest = sha256_file(compiled)
    if raw.exists():
        require(sha256_file(raw) == compiled_digest, "Refusing to overwrite a different raw compiled archive")
    else:
        shutil.copy2(Path(compiled), raw)
    report_path = raw.with_suffix(".json")
    if report_path.exists():
        require(json.loads(report_path.read_text())["ipa_sha256"] == compiled_digest, "Raw archive provenance digest mismatch")
    else:
        raw_report = dict(config, ci_run_id=os.environ.get("GITHUB_RUN_ID"), ci_commit=os.environ.get("GITHUB_SHA"), ipa=raw.name, ipa_sha256=compiled_digest, status="RAW COMPILED IPA; PACKAGING AND VERIFICATION NOT PASSED")
        report_path.write_text(json.dumps(raw_report, indent=2) + "\n")
    return raw


def writable_candidate(raw, ipa):
    # Bazel outputs (and copy2 recovery files) can be 0444. Preserve that raw
    # archive and atomically create a separate owner-writable packaging copy.
    descriptor, name = tempfile.mkstemp(prefix=".jg13-candidate-", dir=ipa.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        shutil.copyfile(raw, temporary)
        temporary.replace(ipa)
    finally:
        temporary.unlink(missing_ok=True)


def main(config=None, *, packaged_api_hash=None):
    if config is None:
        config = json.loads((ROOT / "jerkgram-migration.json").read_text())
    out = ROOT / "artifacts"
    out.mkdir(exist_ok=True)
    artifact_name = f'Jerkgram-{config["product_version"]}-Build{config["build_number"]}'
    if config.get('artifact_suffix'):
        artifact_name += '-' + config['artifact_suffix']
    ipa = out / (artifact_name + ".ipa")
    # Keep an untouched compiled archive before any packaging mutates the candidate.
    # Recovery is diagnostic only: it never bypasses verify() or marks a release valid.
    raw = preserve_raw_ipa(Path(sys.argv[1]), out, artifact_name, config)
    guarded_files = native_files_candidate(config)
    if guarded_files:
        native_files.verify_ipa(raw, raw=True)
    writable_candidate(raw, ipa)
    keychain.package_ipa(ipa)
    if not guarded_files:
        picker.package_file_picker(ipa)
    with tempfile.TemporaryDirectory(prefix="jg13-package-") as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(ipa) as z:
            infos = z.infolist()
            z.extractall(root)
        app = next((root / "Payload").glob("*.app"))
        if guarded_files:
            native_files.embed_picker(app)
        extensions = list((app / "PlugIns").glob("*.appex"))
        bundles = extensions + [app] if packaged_api_hash is not None else [app] + extensions
        require(len(bundles) == 7, "Unexpected main/extension topology")
        for bundle in bundles:
            p = bundle / "Info.plist"
            data = plistlib.loads(p.read_bytes())
            require(data["CFBundleVersion"] == str(config["build_number"]), "Build was not set by source pipeline")
            require(data["CFBundleShortVersionString"] == config["bundle_short_version"], "Bundle version was not set by source pipeline")
            if bundle == app:
                data["CFBundleName"] = data["CFBundleDisplayName"] = "Jerkgram"
                update_release_metadata(data, config)
            if packaged_api_hash is not None:
                require(not (app / "Watch").exists(), "Unexpected Watch app in packaged API profile")
                data["JerkgramTelegramAPIHash"] = packaged_api_hash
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
                entitlements["keychain-access-groups"] = ["C67CF9S4VU.*", "com.apple.token"]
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
    verify(ipa, config, packaged_api_hash)
    report = dict(config, ci_run_id=os.environ.get("GITHUB_RUN_ID"), ci_commit=os.environ.get("GITHUB_SHA"), ipa=ipa.name, ipa_sha256=sha256_file(ipa), status="COMPILED, NOT RUNTIME TESTED")
    if guarded_files:
        report.update(file_picker_sha256=picker.FILE_PICKER_SHA256, file_picker_load="app-delegate-ios26-speech")
    (out / (artifact_name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
    print("IPA metadata VERIFIED; COMPILED, NOT RUNTIME TESTED")


if __name__ == "__main__":
    main()
