"""Prepare the simulator-only Display test host after candidate verification."""
import argparse
import json
import os
from pathlib import Path


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected pinned source for XCTest overlay: {old}")
    return text.replace(old, new)


def simulator(inventory):
    versions = {
        tuple(map(int, runtime["version"].split("."))): runtime["version"]
        for runtime in inventory["runtimes"]
        if runtime["isAvailable"]
        and runtime["identifier"].startswith("com.apple.CoreSimulator.SimRuntime.iOS-")
        and any(
            device["name"] == "iPhone 17" and device["isAvailable"]
            for device in inventory["devices"].get(runtime["identifier"], [])
        )
    }
    if not versions:
        raise ValueError("No usable iPhone 17 simulator")
    requested = os.environ.get("JG_DISPLAY_TEST_RUNTIME")
    if requested and requested not in versions.values():
        raise ValueError(f"Requested simulator runtime is unavailable: {requested}")
    return requested or versions.get((26, 5), versions[min(versions)])


def prepare(source, version):
    display = source / "submodules/Display"
    build = display / "BUILD"
    text = build.read_text()
    options = '    copts = [\n        "-warnings-as-errors",'
    runner = '    name = "DisplayTestRunner",\n    device_type = "iPhone 17",\n    os_version = "26.5",'
    test_runner = '    runner = ":DisplayTestRunner",'
    text = replace(text, options, options + '\n        "-enable-testing",')
    text = replace(text, runner, runner.replace('"26.5"', json.dumps(version)))
    text = replace(text, test_runner, test_runner + '\n    test_host = ":DisplayAccessibilityTestHost",')

    # Keep Display in the XCTest bundle so Swift private vtable references are
    # resolved there. The host owns AsyncDisplayKit to load its Objective-C
    # classes before XCTest attaches.
    host_deps = '''        "TestHost/AccessibilityTestHost.swift",
    ],
    deps = [
        ":Display",
'''
    text = replace(text, host_deps, host_deps.removesuffix('        ":Display",\n'))
    host_app = '    name = "DisplayAccessibilityTestHost",'
    text = replace(text, host_app, host_app + '\n    linkopts = ["-export_dynamic"],')
    scene = '''    <key>UIApplicationSceneManifest</key>
    <dict>
      <key>UIApplicationSupportsMultipleScenes</key>
      <false/>
      <key>UISceneConfigurations</key>
      <dict>
        <key>UIWindowSceneSessionRoleApplication</key>
        <array>
          <dict>
            <key>UISceneConfigurationName</key>
            <string>Display XCTest</string>
            <key>UISceneDelegateClassName</key>
            <string>DisplayTestSceneDelegate</string>
          </dict>
        </array>
      </dict>
    </dict>
'''
    text = replace(text, "    <key>UILaunchScreen</key>\n", scene + "    <key>UILaunchScreen</key>\n")

    asdk_path = source / "submodules/AsyncDisplayKit/BUILD"
    asdk = asdk_path.read_text()
    asdk = replace(asdk, '    name = "AsyncDisplayKit",',
                   '    name = "AsyncDisplayKit",\n    alwayslink = True,')

    host = display / "TestHost/AccessibilityTestHost.swift"
    if "private let linkDisplay: Any.Type = ListViewImpl.self" not in host.read_text():
        raise ValueError("Unexpected Display accessibility test host")
    build.write_text(text)
    asdk_path.write_text(asdk)
    host.write_text("""import UIKit
import AsyncDisplayKit

@objc(Application)
final class Application: UIApplication {
}

@objc(AppDelegate)
final class AppDelegate: UIResponder, UIApplicationDelegate {
}

@objc(DisplayTestSceneDelegate)
final class DisplayTestSceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else {
            return
        }
        let window = UIWindow(windowScene: scene)
        let root = UIViewController()
        root.view.addSubview(ASDisplayNode().view)
        window.rootViewController = root
        window.makeKeyAndVisible()
        self.window = window
    }
}
""")
    # The native picker suite already owns its test target. Use the same
    # available simulator version and test-only Swift visibility as Display.
    picker = source / "submodules/LegacyMediaPickerUI/BUILD"
    picker_text = picker.read_text()
    picker_text = replace(picker_text, options, options + '\n        "-enable-testing",')
    picker_runner = '    name = "LegacyMediaPickerUITestRunner",\n    device_type = "iPhone 17",\n    os_version = "26.5",'
    picker_text = replace(picker_text, picker_runner, picker_runner.replace('"26.5"', json.dumps(version)))
    picker.write_text(picker_text)
    print(f"DisplayTests will use the foreground UIKit host on iPhone 17 / iOS {version}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("simulator_inventory", type=Path)
    arguments = parser.parse_args()
    prepare(arguments.source, simulator(json.loads(arguments.simulator_inventory.read_text())))
