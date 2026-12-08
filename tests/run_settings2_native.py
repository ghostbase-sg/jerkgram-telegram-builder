"""One focused native run on the combined source; no historical suite replay."""
import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(source):
    compiler = shutil.which('swiftc')
    if platform.system() != 'Darwin' or not compiler:
        raise RuntimeError('Native Settings2 verification requires macOS Swift; NOT executed')
    with tempfile.TemporaryDirectory(prefix='settings2-native-') as folder:
        directory = Path(folder)

        def execute(name, files):
            binary = directory / (name + '.bin')
            subprocess.run([compiler, '-O', *map(str, files), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

        # Final188 source enables delivery; legacy materialization stays frozen.
        analytics = source / 'submodules/TelegramUI/Sources/JerkgramAnalyticsV3.swift'
        analytics_text = analytics.read_text()
        assert analytics_text.count('static let productionTransportEnabled = true') == 1
        fixture = (ROOT / 'tests/analytics_v3_native/main.swift').read_text()
        folder = directory / 'analytics-enabled'; folder.mkdir()
        main = folder / 'main.swift'
        # Ordinary fixtures use injected transport, never production network.
        main.write_text(fixture + '\nprecondition(JerkgramAnalyticsV3.productionTransportEnabled)\n')
        execute('analytics-enabled-core', [analytics, main])

        observer = (source / 'submodules/TelegramCore/Sources/JerkgramProfileObserver.swift').read_text()
        # The later clearHistory method owns a distinct multi-owner lifecycle.
        # Extract only the archive queue operation that this fixture exercises.
        assert observer.count('    func archivePerform<T>') == 1
        assert observer.count('    func clearHistory(account: Account, completion:') == 1
        archive_method = '    func archivePerform<T>' + observer.split('    func archivePerform<T>', 1)[1].split('    func clearHistory(account: Account, completion:', 1)[0]
        folder = directory / 'observer-archive'; folder.mkdir()
        main = folder / 'main.swift'
        main.write_text((ROOT / 'tests/settings2_observer_archive_native/main.swift').read_text().replace('    // PRODUCTION_ARCHIVE_PERFORM', archive_method))
        binary = folder / 'test'
        subprocess.run([compiler, '-warnings-as-errors', str(main), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)

        balance = (source / 'submodules/SettingsUI/Sources/Jerkgram/JerkgramLocalBalancePresentation.swift').read_text()
        balance = '\n'.join(line for line in balance.splitlines() if not line.startswith('import '))
        numeric = (source / 'submodules/TelegramPresentationData/Sources/NumericFormat.swift').read_text()
        grouping = 'public func presentationStringsFormattedNumber(_ count: Int64' + numeric.split('public func presentationStringsFormattedNumber(_ count: Int64', 1)[1].split('public func presentationStringsFormattedNumber(_ starsAmount:', 1)[0]
        donation = (source / 'submodules/SettingsUI/Sources/Jerkgram/JerkgramDonationController.swift').read_text()
        currency = 'enum JerkgramDonationCurrency:' + donation.split('enum JerkgramDonationCurrency:', 1)[1].split('public func jerkgramDonationController', 1)[0]
        folder = directory / 'rework-format'; folder.mkdir()
        main = folder / 'main.swift'
        main.write_text('import Foundation\nstruct PresentationDateTimeFormat { let groupingSeparator: String; let decimalSeparator: String }\n' + grouping + '\n' + balance + '\n' + currency + '\n' + (ROOT / 'tests/settings2_rework_native/main.swift').read_text())
        execute('rework-format-test', [main])

        execute('ghost-policy', [source / 'submodules/TelegramCore/Sources/JerkgramGhostModePolicy.swift', ROOT / 'tests/settings2_ghost_native/main.swift'])
        hooks = (source / 'submodules/TelegramCore/Sources/State/Sync/JerkgramStateHooks.swift').read_text()
        marker = 'func ghostBaseIsBotAccount'
        classifier = marker + hooks.split(marker, 1)[1].split('func jerkgramIncludeBotMessagePeers', 1)[0]
        folder = directory / 'history-identity'; folder.mkdir()
        main = folder / 'main.swift'
        main.write_text((ROOT / 'tests/settings2_history_identity/main.swift').read_text().replace('// PRODUCTION_CLASSIFICATION', classifier))
        execute('history-identity', [main])

        account_context = (source / 'submodules/AccountContext/Sources/AccountContext.swift').read_text()
        selection = account_context.split('public struct ChatAvailableMessageActionOptions:', 1)[1].split('public struct ChatAvailableMessageActions', 1)[0]
        small = directory / 'selection'
        small.mkdir()
        main = small / 'main.swift'
        main.write_text('import Foundation\npublic struct ChatAvailableMessageActionOptions:' + selection + (ROOT / 'tests/settings2_selection_native/main.swift').read_text())
        execute('selection-policy', [main])

        controller = (source / 'submodules/SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift').read_text()
        projection = controller.split('private enum JerkgramGhostCompatibilityProjection', 1)[1].split('private func jerkgramGhostConfiguredFlags', 1)[0]
        small = directory / 'projection'
        small.mkdir()
        main = small / 'main.swift'
        main.write_text('import Foundation\nprivate enum JerkgramGhostCompatibilityProjection' + projection + (ROOT / 'tests/settings2_ghost_ui_native/main.swift').read_text())
        execute('ghost-projection', [main])

        # Compile the actual final Foundation module once with six independent
        # regressions. File-private fixture names remain isolated by source file.
        fixtures = [
            ROOT / 'tests/settings2_storage_native/StorageSafetyTests.swift',
            ROOT / 'tests/settings2_storage_native/NativeMediaRetentionTests.swift',
            ROOT / 'tests/settings2_storage_native/StoreTransactionTests.swift',
            ROOT / 'tests/settings2_canonical_native/CanonicalRetentionTests.swift',
            ROOT / 'tests/settings2_storage_native/ArchiveMergeTests.swift',
            ROOT / 'tests/settings2_selective_native/SelectiveCleanupTests.swift',
        ]
        copies = []
        for fixture in fixtures:
            target = directory / fixture.name
            target.write_text(fixture.read_text().replace('@main struct ', 'struct '))
            copies.append(target)
        driver = directory / 'StorageDriver.swift'
        calls = '\n'.join('try ' + fixture.stem + '.main()' for fixture in fixtures)
        driver.write_text('@main struct Settings2StorageDriver { static func main() throws {\n' + calls + '\n} }\n')
        execute('storage-regressions', [*sorted((source / 'submodules/JerkgramCore/Sources').glob('*.swift')), *copies, driver])
        flow = (source / 'submodules/SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift').read_text()
        # The portable native-reference validator depends on Postbox Namespaces
        # and is compiled by the real app graph, not this Foundation-only fixture.
        assert flow.count('private func jerkgramArchiveFileDigest') == 1
        assert flow.count('private func jerkgramValidatePortableMediaEvents') == 1
        assert flow.count('private func jerkgramArchiveMediaPath') == 1
        helpers = flow.split('private func jerkgramArchiveFileDigest', 1)[1].split('private func jerkgramValidatePortableMediaEvents', 1)[0]
        helpers += 'private func jerkgramArchiveMediaPath' + flow.split('private func jerkgramArchiveMediaPath', 1)[1].split('// This bridge is used only', 1)[0]
        safety = directory / 'ArchiveFileSafetyTests.swift'
        safety.write_text('import Foundation\nimport CryptoKit\nprivate func jerkgramArchiveFileDigest' + helpers + (ROOT / 'tests/settings2_archive_native/FileSafetyTests.swift').read_text())
        execute('archive-file-safety', [*sorted((source / 'submodules/JerkgramCore/Sources').glob('*.swift')), safety])
        enqueue = (source / 'submodules/TelegramCore/Sources/PendingMessages/EnqueueMessage.swift').read_text()
        boundary = enqueue.split('    // JG settings2 native cleanup boundary begin\n', 1)[1].split('    // JG settings2 native cleanup boundary end', 1)[0]
        retention = (source / 'submodules/JerkgramCore/Sources/JerkgramRetention.swift').read_text()
        policy = retention.split('public enum JerkgramHistoryDuration', 1)[1].split('public final class JerkgramRetentionStore', 1)[0]
        planner = '/// Actual retained-file limits.' + retention.split('/// Actual retained-file limits.', 1)[1]
        prune = 'private func ghostBasePruneEmptyDeletedMediaDirectories' + enqueue.split('private func ghostBasePruneEmptyDeletedMediaDirectories', 1)[1].split('private enum GhostBaseDeletedMediaCache', 1)[0]
        # Use the actual production root too: Foundation distinguishes file
        # and directory URL representations on Darwin. A hand-written root
        # double can invalidate otherwise safe owner-path checks.
        cache = enqueue.split('private enum GhostBaseDeletedMediaCache {', 1)[1]
        root_signature = '    static func root(mediaBox: MediaBox) -> URL {'
        assert cache.count(root_signature) == 1
        root = root_signature + cache.split(root_signature, 1)[1].split('    private static func safe(', 1)[0]
        code = (ROOT / 'tests/settings2_native_cleanup/main.swift').read_text()
        assert code.count('// PRODUCTION_ROOT') == 1
        code = code.replace('// PRODUCTION_ROOT', root).replace('// PRODUCTION_BOUNDARY', boundary).replace('// PRODUCTION_PRUNE', prune.replace('Darwin.rmdir', 'rmdir'))
        folder = directory / 'native-media'; folder.mkdir()
        main = folder / 'main.swift'
        main.write_text('import Foundation\npublic enum JerkgramHistoryDuration' + policy + '\n' + planner + '\n' + code)
        execute('native-media-queue', [main])


    print('Settings2 focused native components PASS; UIKit app/device verification remains separate', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    run(parser.parse_args().source_root.resolve())
