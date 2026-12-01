#!/usr/bin/env python3
"""Package the compiled source app using the two audited Stable sideload assets."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import zipfile
import jerkgram_finalize_build126_keychain_package1 as keychain
import jerkgram_finalize_build128_file_picker_package1 as picker

ROOT = Path(__file__).resolve().parents[1]
PERFORMANCE_BUNDLE_ID = "com.jerkgram.ios.next"
PACKAGED_API_HASH_KEY = "JerkgramTelegramAPIHash"
COMPATIBILITY_DYLIBS = (keychain.ASSET.name, picker.FILE_PICKER_NAME)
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
        require(main.get("CFBundleIcons", {}).get("CFBundlePrimaryIcon", {}).get("CFBundleIconName") == "JerkgramGlassReveal", "Primary Jerkgram icon lost")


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
    raw = Path(sys.argv[1])
    with tempfile.TemporaryDirectory(prefix="jg13-package-") as tmp:
        root = Path(tmp)
        subprocess.run(["ditto", "-x", "-k", "--norsrc", str(raw), str(root)], check=True)
        app, = (root / "Payload").glob("*.app")
        bundles = sorted((app / "PlugIns").glob("*.appex")) + [app]
        require(len(bundles) == 7, "Unexpected main/extension topology")
        app_executable = app / plistlib.loads((app / "Info.plist").read_bytes())["CFBundleExecutable"]
        frameworks = app / "Frameworks"
        frameworks.mkdir(exist_ok=True)
        approved_dylibs = {
            frameworks / keychain.ASSET.name: keychain.approved_dylib(keychain.ASSET),
            frameworks / picker.FILE_PICKER_NAME: picker.approved_file_picker().data,
        }
        executable = keychain.inject_load_dylib(app_executable.read_bytes(), keychain.INSTALL_NAME)
        app_executable.write_bytes(keychain.inject_load_dylib(executable, picker.FILE_PICKER_INSTALL_NAME))
        for path, data in approved_dylibs.items():
            path.write_bytes(data)
            path.chmod(0o755)
        signing = ["codesign", "--force", "--sign", "-", "--timestamp=none"]
        signed_dylibs = {}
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
            # Sign nested frameworks first so the enclosing bundle seals its plist and code.
            frameworks = bundle / "Frameworks"
            for framework in sorted(frameworks.glob("*.framework")):
                subprocess.run([*signing, str(framework)], check=True)
            for library in sorted(frameworks.glob("*.dylib")):
                subprocess.run([*signing, str(library)], check=True)
                if library in approved_dylibs:
                    subprocess.run(["codesign", "--verify", "--strict", "--all-architectures", str(library)], check=True)
                    signed_dylibs[library.name] = sha256_file(library)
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
            subprocess.run([*signing, "--generate-entitlement-der", "--entitlements", str(ep), str(bundle)], check=True)
        require(signed_dylibs.keys() == set(COMPATIBILITY_DYLIBS), "Missing signed compatibility dylib")
        # Keep the reference outside the IPA so verification uses the packager's signed inputs.
        manifest = {
            "ipa": ipa.name,
            "ci_commit": os.environ.get("GITHUB_SHA"),
            "ci_run_id": os.environ.get("GITHUB_RUN_ID"),
            "ci_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "signed_dylib_sha256": signed_dylibs,
        }
        ipa.with_suffix(".dylibs.json").write_text(json.dumps(manifest, indent=2) + "\n")
        replacement = ipa.with_suffix(".tmp")
        replacement.unlink(missing_ok=True)
        subprocess.run(["ditto", "-c", "-k", "--keepParent", "--norsrc", str(root / "Payload"), str(replacement)], check=True)
        replacement.replace(ipa)
    verify(ipa, config, expected_api_hash=api_hash)
    report = dict(config, ci_run_id=os.environ.get("GITHUB_RUN_ID"), ci_commit=os.environ.get("GITHUB_SHA"), ipa=ipa.name, ipa_sha256=sha256_file(ipa), status="COMPILED, NOT RUNTIME TESTED")
    (out / (artifact_name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
    print("IPA metadata VERIFIED; COMPILED, NOT RUNTIME TESTED")


if __name__ == "__main__":
    main()
