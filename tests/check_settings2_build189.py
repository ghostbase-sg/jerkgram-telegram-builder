"""Source contracts only; never claim touch/layout or deletion execution."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--source-root', type=Path, required=True)
args = parser.parse_args()
source = args.source_root
for name, expected in json.loads((ROOT / 'docs/settings-2/build189/frozen-source.json').read_text()).items():
    assert hashlib.sha256((source / name).read_bytes()).hexdigest() == expected, name
read = lambda name: (source / name).read_text()
adapter = read('submodules/SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift')
assert adapter.count('.withUpdated(theme: presentationData.theme)') == 2
assert 'if page == .messages { controller.alwaysSynchronous = true }' in adapter
reaction = read('submodules/TelegramUI/Components/Settings/QuickReactionSetupController/Sources/ReactionChatPreviewItem.swift')
assert 'self.maskNode.isUserInteractionEnabled = false' in reaction
assert 'self.previewRecognizer?.isEnabled = self.item?.previewAllowsMessageInteraction != true && self.item?.previewContextMenu == nil' in reaction
assert 'openMessageContextMenu: item.previewContextMenu' in reaction
assert 'params.width - 16.0' not in reaction
preview = read('submodules/SettingsUI/Sources/Jerkgram/JerkgramMessagesPreviewItem.swift')
assert 'text: quote + "\\n" + self.reply' in preview
assert 'type: .BlockQuote(isCollapsed: false)' in preview
context = read('submodules/TelegramUI/Sources/JerkgramSettingsPreviewContext.swift')
assert 'ChatMessageContextExtractedContentSource' in context
assert 'source: .extracted(source)' in context
assert 'dismiss(completion: openHistory)' in context
assert context.count('ContextMenuActionItem(') == 1
assert 'sourceTransitionSurface: nil' in context
storage = read('submodules/TelegramUI/Components/StorageUsageScreen/Sources/PieChartComponent.swift')
assert 'selectedCategories: Set<StorageUsageScreenComponent.Category>' in storage
assert 'isReadOnly: false' in storage
assert 'actionEnabled: !component.isCleaning && displayBytes > 0' in storage
controller = read('submodules/SettingsUI/Sources/Jerkgram/JerkgramDataAndBackupController.swift')
assert 'JerkgramSelectiveCleanup.apply(' in controller
assert 'jerkgramClearLocalProfileHistory(' in controller
assert '.destructiveAction' in controller
assert 'cleanupPlan(' not in controller
assert 'withFlushedWrites' in controller
store = read('submodules/TelegramCore/Sources/JerkgramProfileHistoryStore.swift')
assert 'func clearHistory(defaults: UserDefaults? = nil, validateSession:' in store
assert 'if self.wasManuallyCleared() { return true }' in store
assert 'PRAGMA wal_checkpoint(TRUNCATE)' in store
assert 'ancestor.path == owner.path' in read('submodules/JerkgramCore/Sources/JerkgramSelectiveCleanup.swift')
assert 'public static let build = "189"' in read('submodules/TelegramPresentationData/Sources/JerkgramStrings.swift')
print('PASS Build189 source contracts and 18 frozen owners; runtime/Swift/layout remain separate')
