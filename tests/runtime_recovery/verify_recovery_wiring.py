#!/usr/bin/env python3
"""Cross-owner source regression gate; not a substitute for iOS runtime."""
import pathlib, sys
r=pathlib.Path(sys.argv[1])
def read(p): return (r/p).read_text()
config=read('submodules/BuildConfig/Sources/BuildConfig.m')
key=read('submodules/BuildConfig/Sources/JerkgramNativeKeyFile.c')
delegate=read('submodules/TelegramUI/Sources/AppDelegate.swift')
archive=read('submodules/SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift')
picker=read('submodules/LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift')
directory=config.split('static NSString *JerkgramDiagnosticsDirectory',1)[1].split('static NSString',1)[0]
assert '@"jerkgram-extension-diagnostics"' in directory
assert '@"telegram-data/' not in directory
assert 'legacyDiagnosticsOnly(dirfd(dir))' in key
assert 'AT_SYMLINK_NOFOLLOW' in key
startup=delegate.split('func application(_ application: UIApplication, didFinishLaunchingWithOptions',1)[1].split('func application(_ application: UIApplication, configurationForConnecting',1)[0]
assert startup.count('self.launchStorageAlert = alert')==3
assert 'self.mainWindow?.presentNative(alert)' not in startup
attach=delegate.split('func attach(scene:',1)[1].split('func ',1)[0]
assert 'self.window?.makeKeyAndVisible()' in attach
activation=delegate.split('func handleDidBecomeActive()',1)[1].split('func applicationWillTerminate',1)[0]
assert 'root.viewIfLoaded?.window != nil' in activation and 'root.present(alert, animated: true)' in activation
export=archive.split('private func jerkgramPresentConfirmedArchiveExport',1)[1].split('private final class JerkgramRuntimeRetentionStore',1)[0]
assert 'Queue.concurrentDefaultQueue().async' in export
# The first main-queue hop reads the Winter snapshot. Only the later
# controller-bound hop may present the completed archive.
worker = export.index('Queue.concurrentDefaultQueue().async')
snapshot = export.index('WinterPreferences.shared.changes')
sealed = export.index('SSZipArchive.createZipFile')
handoff = export.index('Queue.mainQueue().async { [weak controller] in', sealed)
assert worker < export.index('Queue.mainQueue().async') < snapshot < sealed
assert sealed < handoff < export.index('presentNativeFileExport')
assert 'guard let operation' in export and 'Could not start the export.' in export
assert 'guard context.account.jerkgramArchiveAccessAllowed()' in export
assert 'releaseSource: { operation.finish() }' in export
assert 'mode: .export' not in export
diag=archive.split('public func jerkgramPresentBotBridgeDiagnosticExport',1)[1].split('// MARK: Expanded archive',1)[0]
assert 'presentNativeFileExport' in diag and 'releaseSource: { lease.release() }' in diag
native=picker.split('final class NativeFileExportPicker',1)[1].split('/// The host\'s own content:',1)[0]
lifetime=read('submodules/LegacyMediaPickerUI/Sources/DocumentExportLifetime.swift')
assert 'deinit {' in lifetime and 'self.releaseSource()' in lifetime and 'self.receiveResult = nil' in lifetime
for required in ('DocumentExportLifetime','self.exportLifetime?.finish','UIDocumentPickerDelegate', 'documentPickerWasCancelled','didPickDocumentsAt',
                 'precondition(Thread.isMainThread)','attributes[.type] as? FileAttributeType == .typeRegular','size.int64Value > 0',
                 'presenter.viewIfLoaded?.window === window','presenter.presentedViewController == nil',
                 'NativeFileExportPicker(forExporting: [url], asCopy: true)','picker.delegate = picker'):
    # UIDocumentPickerDelegate is in the declaration itself.
    assert required in native, required
assert 'override func viewDidDisappear' not in native
assert 'completionAfterDismissal' in picker.split('public func legacyICloudFilePicker',1)[1]
print('PASS: diagnostic owner separation, deferred startup failure, actual two export handoffs and native source lease')
