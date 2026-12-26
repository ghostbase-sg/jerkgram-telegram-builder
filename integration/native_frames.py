"""Record the actual Tide drawing code with a synthetic session on a fresh simulator.

No credentials, audio, external data, asset uploads or access to existing devices.
Always inspect the VFR movie with tools/animation_sheet.py before judging rendering.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import plistlib
import signal
import subprocess as sp
import sys
import tempfile
import time

KIT = Path(__file__).resolve().parent
BUNDLE = "org.jerkgram.tests.frames230"
RUNTIME = "com.apple.CoreSimulator.SimRuntime.iOS-27-1"
APP = "TideFrames"
CTL = ["xcrun", "simctl"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs(root, manifest):
    tide = root / "submodules/JerkgramTide"
    display = [root / "submodules/Display/Source" / (f+".swift")
               for f in ("Font", "JerkgramFonts", "JerkgramFontMetrics", "JerkgramFontLibrary")]
    prefs = [root / "submodules/TelegramUIPreferences/Sources/TidePlayerBackgroundMode.swift"]
    code = sorted((tide / "Core").glob("*.swift")) + [tide / "UI" / (f+".swift") for f in (
        "TideLyricFont", "TideLineCell", "TideSurface", "TideProbe", "ArtworkStage", "LyricsPane")]
    actual = {p.relative_to(root).as_posix(): digest(p) for p in display+prefs+code}
    core = {k for k in manifest["files"] if k.startswith("submodules/JerkgramTide/Core/") and k.endswith(".swift")}
    require(core and core <= set(actual) and all(manifest["files"].get(k) == v for k, v in actual.items()),
            "drawing input differs from staged product")
    return display, prefs, code, actual


def build(work, display, prefs, code):
    sdk = sp.check_output(["xcrun", "--sdk", "iphonesimulator", "--show-sdk-path"], text=True).strip()
    swift = ["xcrun", "--sdk", "iphonesimulator", "swiftc", "-sdk", sdk, "-target",
             "arm64-apple-ios16.0-simulator", "-swift-version", "5", "-whole-module-optimization",
             "-I", work, "-L", work]
    for name, sources in (("Display", display), ("TelegramUIPreferences", prefs)):
        sp.run(swift + ["-emit-library", "-static", "-emit-module", "-module-name", name,
                        "-emit-module-path", work / (name+".swiftmodule"),
                        "-o", work / ("lib"+name+".a")] + sources, check=True, timeout=180, cwd=work)
    app = work / (APP+".app")
    app.mkdir()
    plist = dict(CFBundleName=APP, CFBundleExecutable=APP, CFBundleIdentifier=BUNDLE, CFBundlePackageType="APPL",
                 CFBundleShortVersionString="2.0.0", CFBundleVersion="230", MinimumOSVersion="16.0",
                 LSRequiresIPhoneOS=True, CFBundleSupportedPlatforms=["iPhoneSimulator"], UIDeviceFamily=[1],
                 UILaunchScreen={}, UIApplicationSceneManifest=dict(UIApplicationSupportsMultipleScenes=False),
                 UISupportedInterfaceOrientations=["UIInterfaceOrientationPortrait"])
    (app / "Info.plist").write_bytes(plistlib.dumps(plist))
    sp.run(swift + ["-O", "-parse-as-library", "-lDisplay", "-lTelegramUIPreferences", "-module-name", APP,
                    "-o", app / APP] + code + [KIT / "TideFrames.swift"], check=True, cwd=work, timeout=420)
    sp.run(["codesign", "--force", "--sign", "-", "--timestamp=none", app], check=True, timeout=45)
    return app


def wait(path, limit):
    deadline = time.monotonic() + limit
    while not path.is_file():
        if time.monotonic() > deadline:
            raise TimeoutError(path.name)
        time.sleep(0.1)


def capture(device, app, out):
    def ctl(*args, timeout=60):
        return sp.check_output(CTL + [args[0], device, *args[1:]], text=True, timeout=timeout).strip()

    ctl("bootstatus", "-b", timeout=240)
    ctl("install", app)
    ctl("launch", BUNDLE)
    docs = Path(ctl("get_app_container", BUNDLE, "data")) / "Documents"
    try:
        wait(docs / "ready", 45)
        movie = out / "tide.mp4"
        with (out / "record.log").open("w") as log:
            record = sp.Popen(CTL + ["io", device, "recordVideo", "--codec=h264", "--force", movie],
                              stdout=log, stderr=sp.STDOUT)
            try:
                time.sleep(1.7)
                require(record.poll() is None, "recording did not start")
                (docs / "go").touch(exist_ok=False)
                wait(docs / "done.json", 35)
                time.sleep(0.6)
            finally:
                if record.poll() is None:
                    record.send_signal(signal.SIGINT)
                record.wait(timeout=45)
        require(movie.stat().st_size > 8192, "recording missing")
        trace = json.loads((docs / "done.json").read_text())
        (out / "trace.json").write_text(json.dumps(trace, sort_keys=True, indent=2))
        return trace
    except Exception:
        ctl("io", "screenshot", out / "failure.png")
        raise


def main():
    root = Path(sys.argv[1]).resolve(strict=True)
    source = KIT / "source.json"
    manifest = json.loads(source.read_text())
    display, prefs, code, actual = inputs(root, manifest)
    out = Path(sys.argv[2]).resolve()
    out.mkdir(exist_ok=False)
    require(sys.platform == "darwin" and os.uname().machine == "arm64", "arm64 Apple host required")
    require(os.environ["GITHUB_REPOSITORY"] == "ghostbase-sg/jerkgram-telegram-builder"
            and os.environ["GITHUB_REF"] == "refs/heads/infra/jg2-foundation-native", "isolated lane only")
    from simulator_device import create_device
    receipt = dict(head=manifest["head"], tree=manifest["tree"], source=digest(source),
                   run=os.environ["GITHUB_RUN_ID"], builder=os.environ["GITHUB_SHA"], inputs=actual,
                   runtime=RUNTIME, driver=digest(Path(__file__)), fixture=digest(KIT / "TideFrames.swift"))
    with tempfile.TemporaryDirectory() as work:
        app = build(Path(work).resolve(), display, prefs, code)
        model, device = create_device(RUNTIME)
        try:
            trace = capture(device, app, out)
            receipt.update(model=model, movie=digest(out / "tide.mp4"), trace=digest(out / "trace.json"))
            (out / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2))
            require({row['phase'] for row in trace if row['ready']} == {0, 1, 2, 3, 4}, "incomplete drawing trace")
            require(len({row['samples'] for row in trace if row['phase'] > 0}) == 1, "unexpected motion read")
            require(all(row['playing'] and row['field'] == 0 for row in trace if row['phase'] == 3),
                    "thermal scenario lost playback")
            require(all(not row['playing'] and row['field'] > 0 for row in trace if row['phase'] == 4),
                    "pause scenario lost normal budget")
            print("Tide frames for manual inspection", model, len(trace), receipt["movie"])
        finally:
            sp.run(CTL + ["shutdown", device], check=False, timeout=60)
            sp.run(CTL + ["delete", device], check=True, timeout=60)


if __name__ == "__main__":
    main()
