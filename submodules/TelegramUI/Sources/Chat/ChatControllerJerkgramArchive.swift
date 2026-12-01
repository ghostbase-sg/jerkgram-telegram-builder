import Foundation
import UIKit
import AccountContext
import ChatInterfaceState
import CryptoKit
import LegacyMediaPickerUI
import ZipArchive
import Display
import Postbox
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData
import TelegramStringFormatting
import PresentationDataUtils
import TextFormat

extension ChatControllerImpl {
    func openJerkgramDeletedMessages(peerId: PeerId, before: Data? = nil) {
        let thread: Int64?
        if case let .replyThread(message) = self.chatLocation {
            thread = message.threadId
        } else {
            thread = nil
        }
        let _ = (self.context.account.jerkgramArchivedPage(peerId: peerId, threadId: thread, kind: .deletion, before: before)
        |> deliverOnMainQueue).startStandalone(next: { [weak self] page in
            guard let self, self.chatLocation.peerId == peerId else { return }
            let entries = page.records
            let data = self.presentationData
            let russian = data.strings.baseLanguageCode == "ru"
            let sheet = ActionSheetController(presentationData: data)
            var items: [ActionSheetItem] = []
            if entries.isEmpty && page.next == nil {
                items.append(ActionSheetTextItem(title: russian ? "Сохранённых сообщений нет." : "No saved messages."))
            }
            for record in entries {
                let title = record.text.isEmpty ? stringForDate(timestamp: Int32(clamping: record.timestamp), strings: data.strings)
                    : String(record.text.prefix(80)).replacingOccurrences(of: "\n", with: " ")
                items.append(ActionSheetButtonItem(title: title, color: .accent, action: { [weak self, weak sheet] in
                    sheet?.dismissAnimated()
                    self?.openJerkgramDeletedMessage(peerId: peerId, record: record)
                }))
            }
            if page.unreadableEntries > 0 {
                let count = page.unreadableEntries
                items.append(ActionSheetTextItem(title: russian ? "Не удалось прочитать записей: \(count). Данные сохранены." :
                    "Could not read \(count) entries. Their data was kept."))
            }
            if let next = page.next {
                items.append(ActionSheetButtonItem(title: russian ? "Следующая страница" : "Next page", color: .accent, action: { [weak self, weak sheet] in
                    sheet?.dismissAnimated()
                    self?.openJerkgramDeletedMessages(peerId: peerId, before: next)
                }))
            }
            items.append(ActionSheetButtonItem(title: russian ? "Хранение архива" : "Archive retention", color: .accent, action: { [weak self, weak sheet] in
                sheet?.dismissAnimated()
                self?.openJerkgramRetention(peerId: peerId)
            }))
            items.append(ActionSheetButtonItem(title: russian ? "Экспорт событий чата" : "Export chat events", color: .accent, action: { [weak self, weak sheet] in
                sheet?.dismissAnimated()
                self?.exportJerkgramArchive(peerId: peerId)
            }))
            if !self.context.account.testingEnvironment {
                items.append(ActionSheetButtonItem(title: russian ? "Импорт истории из архива" : "Import archive history", color: .accent, action: { [weak self, weak sheet] in
                    sheet?.dismissAnimated()
                    self?.importJerkgramArchive()
                }))
            }
            sheet.setItemGroups([ActionSheetItemGroup(items: items), ActionSheetItemGroup(items: [
                ActionSheetButtonItem(title: data.strings.Common_Cancel, color: .accent, font: .bold, action: { [weak sheet] in
                    sheet?.dismissAnimated()
                })
            ])])
            self.present(sheet, in: .window(.root))
        })
    }

    private func openJerkgramDeletedMessage(peerId: PeerId, record: JerkgramArchivedMessage) {
        guard self.chatLocation.peerId == peerId, self.context.account.jerkgramShowsDeletedMessages else { return }
        let data = self.presentationData
        let russian = data.strings.baseLanguageCode == "ru"
        var actions: [TextAlertAction] = []
        if record.media != nil || record.originalStableId == nil {
            actions.append(TextAlertAction(type: .genericAction, title: russian ? "Открыть медиа" : "Open retained media", action: { [weak self] in
                guard let self else { return }
                let _ = (self.context.account.jerkgramArchivedMedia(peerId: peerId, record: record)
                |> deliverOnMainQueue).startStandalone(next: { [weak self] media in
                    guard let self, self.chatLocation.peerId == peerId else { return }
                    if media.isEmpty {
                        self.present(textAlertController(context: self.context, title: nil,
                            text: russian ? "Сохранённого медиа нет." : "No retained media is available.",
                            actions: [TextAlertAction(type: .defaultAction, title: data.strings.Common_OK, action: {})]), in: .window(.root))
                        return
                    }
                    let items: [Any] = media.map {
                        switch $0 {
                        case let .file(url): return url
                        case let .bytes(bytes): return bytes
                        }
                    }
                    let controller = UIActivityViewController(activityItems: items, applicationActivities: nil)
                    controller.popoverPresentationController?.sourceView = self.view
                    self.present(controller, animated: true)
                })
            }))
        }
        if self.context.account.jerkgramQuotesDeletedMessages, !record.text.isEmpty {
            actions.append(TextAlertAction(type: .genericAction, title: russian ? "Цитировать" : "Quote in composer", action: { [weak self] in
                guard let self, self.chatLocation.peerId == peerId, self.context.account.jerkgramQuotesDeletedMessages else { return }
                let input = self.presentationInterfaceState.interfaceState.effectiveInputState.inputText
                guard let quote = record.portableReplySuffix(draftUTF16Length: input.length, maximumUTF16: 4096) else {
                    self.present(textAlertController(context: self.context, title: nil,
                        text: russian ? "В черновике не осталось места для цитаты." : "The draft has no room for a quote.",
                        actions: [TextAlertAction(type: .defaultAction, title: data.strings.Common_OK, action: {})]), in: .window(.root))
                    return
                }
                self.updateChatPresentationInterfaceState(interactive: true, saveInterfaceState: true) { state in
                    let draft = NSMutableAttributedString(attributedString: state.interfaceState.effectiveInputState.inputText)
                    draft.append(chatInputStateStringWithAppliedEntities(quote.text, entities: quote.entities))
                    return state.updatedInterfaceState { $0.withUpdatedEffectiveInputState(ChatTextInputState(inputText: draft)) }
                }
            }))
        }
        actions.append(TextAlertAction(type: .defaultAction, title: data.strings.Common_OK, action: {}))
        let mediaStatus: String?
        switch record.mediaOmission {
        case .notCached: mediaStatus = russian ? "Медиа не было загружено." : "Media had not been downloaded."
        case .budget: mediaStatus = russian ? "Медиа не сохранено из-за лимита архива." : "Media exceeds the archive budget."
        case .cannotRetain: mediaStatus = russian ? "Не удалось сохранить файл." : "The media file could not be retained."
        case nil: mediaStatus = nil
        }
        let body = [record.text, mediaStatus].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: "\n\n")
        self.present(textAlertController(context: self.context, title: stringForDate(timestamp: Int32(clamping: record.timestamp), strings: data.strings),
            text: body, actions: actions, actionLayout: .vertical), in: .window(.root))
    }
}

private extension ChatControllerImpl {
    func openJerkgramRetention(peerId: PeerId, accountScope: Bool = false) {
        let account = self.context.account
        let _ = (account.jerkgramArchiveRetention()
        |> deliverOnMainQueue).startStandalone(next: { [weak self] retention in
            guard let self else { return }
            let data = self.presentationData
            let russian = data.strings.baseLanguageCode == "ru"
            let key = String(peerId.toInt64())
            let override = retention.overrides[key]
            let history = accountScope ? retention.account.history : (override?.history ?? retention.account.history)
            let media = accountScope ? retention.account.media : (override?.media ?? retention.account.media)

            func historyLabel(_ duration: JerkgramArchiveHistoryDuration) -> String {
                if duration == .disabled { return russian ? "Выкл." : "Off" }
                if let days = duration.days { return russian ? "\(days) дн." : "\(days) days" }
                return russian ? "Без срока" : "Forever"
            }
            func mediaLabel(_ limit: JerkgramArchiveMediaLimit) -> String {
                if let bytes = limit.bytes { return "\(bytes / 1_048_576) MiB" }
                return russian ? "Без лимита" : "Unlimited"
            }

            let rows: [(String, () -> Void)] = [
                ((russian ? "История: " : "History: ") + historyLabel(history), { [weak self] in
                    self?.presentJerkgramOptions(JerkgramArchiveHistoryDuration.allCases.map { value in
                        (historyLabel(value), { _ = account.updateJerkgramArchiveRetention { configuration in
                            if accountScope {
                                configuration.account.history = value
                            } else {
                                configuration.overrides[key, default: .init()].history = value
                            }
                        }.startStandalone() })
                    })
                }),
                ((russian ? "Медиа: " : "Media: ") + mediaLabel(media), { [weak self] in
                    self?.presentJerkgramOptions(JerkgramArchiveMediaLimit.allCases.map { value in
                        (mediaLabel(value), { _ = account.updateJerkgramArchiveRetention { configuration in
                            if accountScope {
                                configuration.account.media = value
                            } else {
                                configuration.overrides[key, default: .init()].media = value
                            }
                        }.startStandalone() })
                    })
                })
            ]
            var actions = rows
            if !accountScope {
                actions.append((russian ? "Настройки аккаунта" : "Account defaults", { [weak self] in self?.openJerkgramRetention(peerId: peerId, accountScope: true) }))
                actions.append((override?.capture == false ? (russian ? "Включить захват" : "Enable capture") : (russian ? "Отключить захват" : "Disable capture"), {
                    let _ = account.updateJerkgramArchiveRetention { $0.overrides[key, default: .init()].capture = override?.capture == false }.startStandalone()
                }))
                actions.append((russian ? "Удалить просроченное" : "Remove expired entries", { [weak self] in
                    self?.confirmJerkgramArchiveCleanup(peerId: peerId)
                }))
                actions.append((russian ? "Сбросить настройки чата" : "Reset chat overrides", {
                    let _ = account.updateJerkgramArchiveRetention { $0.overrides.removeValue(forKey: key) }.startStandalone()
                }))
            }
            self.presentJerkgramOptions(actions)
        })
    }

    func confirmJerkgramArchiveCleanup(peerId: PeerId) {
        let data = self.presentationData
        let russian = data.strings.baseLanguageCode == "ru"
        let confirm = TextAlertAction(type: .destructiveAction, title: russian ? "Удалить" : "Remove", action: { [weak self] in
            guard let self else { return }
            let _ = (self.context.account.purgeExpiredJerkgramArchive(peerId: peerId)
            |> deliverOnMainQueue).startStandalone(next: { [weak self] count in
                guard let self else { return }
                self.present(textAlertController(context: self.context, title: nil,
                    text: russian ? "Удалено записей: \(count)." : "Removed \(count) entries.",
                    actions: [TextAlertAction(type: .defaultAction, title: data.strings.Common_OK, action: {})]), in: .window(.root))
            })
        })
        self.present(textAlertController(context: self.context, title: nil,
            text: russian ? "Удалить записи этого чата с истёкшим сроком хранения?" : "Remove this chat’s expired archive entries?",
            actions: [TextAlertAction(type: .genericAction, title: data.strings.Common_Cancel, action: {}), confirm]), in: .window(.root))
    }

    func presentJerkgramOptions(_ options: [(String, () -> Void)]) {
        let sheet = ActionSheetController(presentationData: self.presentationData)
        let items: [ActionSheetItem] = options.map { title, select in
            ActionSheetButtonItem(title: title, color: .accent, action: { [weak sheet] in
                sheet?.dismissAnimated()
                select()
            })
        }
        let cancel = ActionSheetButtonItem(title: self.presentationData.strings.Common_Cancel, color: .accent, font: .bold, action: { [weak sheet] in sheet?.dismissAnimated() })
        sheet.setItemGroups([ActionSheetItemGroup(items: items), ActionSheetItemGroup(items: [cancel])])
        self.present(sheet, in: .window(.root))
    }
}

private extension ChatControllerImpl {
    func exportJerkgramArchive(peerId: PeerId) {
        let file = TempBox.shared.tempFile(fileName: "jerkgram-events.jsonl")
        let url = URL(fileURLWithPath: file.path)
        guard FileManager.default.createFile(atPath: file.path, contents: nil) else {
            TempBox.shared.dispose(file)
            return
        }
        let _ = (self.context.account.exportJerkgramArchiveHistory(peerId: peerId, to: url)
        |> deliverOnMainQueue).startStandalone(next: { [weak self] saved in
            guard let self, saved else {
                TempBox.shared.dispose(file)
                if let self {
                    let russian = self.presentationData.strings.baseLanguageCode == "ru"
                    self.present(textAlertController(context: self.context, title: nil,
                        text: russian ? "Не удалось экспортировать архив." : "Could not export archive.",
                        actions: [TextAlertAction(type: .defaultAction, title: self.presentationData.strings.Common_OK, action: {})]), in: .window(.root))
                }
                return
            }
            let picker = legacyICloudFilePicker(theme: self.presentationData.theme, mode: .export, url: url,
                dismissed: { TempBox.shared.dispose(file) }, completion: { _ in })
            self.present(picker, in: .window(.root))
        })
    }

    func importJerkgramArchive() {
        let account = self.context.account
        let picker = legacyICloudFilePicker(theme: self.presentationData.theme) { [weak self] urls in
            guard let url = urls.first else { return }
            if url.pathExtension.lowercased() == "jsonl" {
                let file = TempBox.shared.tempFile(fileName: "import.jsonl")
                Queue.concurrentDefaultQueue().async { [weak self] in
                    let access = url.startAccessingSecurityScopedResource()
                    defer { if access { url.stopAccessingSecurityScopedResource() } }
                    do {
                        let copy = URL(fileURLWithPath: file.path)
                        try FileManager.default.copyItem(at: url, to: copy)
                        let _ = (account.importJerkgramArchiveJSONLines(from: copy)
                        |> afterDisposed { TempBox.shared.dispose(file) }
                        |> deliverOnMainQueue).startStandalone(next: { [weak self] count in
                            self?.showJerkgramImportResult(count: count)
                        })
                    } catch {
                        TempBox.shared.dispose(file)
                        Queue.mainQueue().async { [weak self] in self?.showJerkgramImportResult(count: nil) }
                    }
                }
                return
            }
            Queue.concurrentDefaultQueue().async { [weak self] in
                let result = Result {
                    let bytes = try JerkgramArchiveImport.read(url, account: account.peerId.toInt64())
                    return try account.importJerkgramLegacyEvents(bytes)
                }
                Queue.mainQueue().async { [weak self] in
                    guard let self else { return }
                    switch result {
                    case let .success(signal):
                        let _ = (signal |> deliverOnMainQueue).startStandalone(next: { [weak self] count in
                            self?.showJerkgramImportResult(count: count)
                        })
                    case .failure:
                        self.showJerkgramImportResult(count: nil)
                    }
                }
            }
        }
        self.present(picker, in: .window(.root))
    }

    func showJerkgramImportResult(count: Int?) {
        let data = self.presentationData
        let russian = data.strings.baseLanguageCode == "ru"
        let text: String
        if let count {
            text = russian ? "Добавлено записей: \(count). Исходный архив сохранён." : "Added \(count) entries. The original archive is preserved."
        } else {
            text = russian ? "Не удалось прочитать историю для текущего аккаунта." : "Could not read archive history for this account."
        }
        self.present(textAlertController(context: self.context, title: nil, text: text,
            actions: [TextAlertAction(type: .defaultAction, title: data.strings.Common_OK, action: {})]), in: .window(.root))
    }
}

private enum JerkgramArchiveImport {
    private struct Manifest: Decodable {
        struct Account: Decodable {
            struct Payload: Decodable {
                let component: String
                let relativePath: String
                let uncompressedBytes: Int
                let sha256: String
            }
            let accountPeerId: Int64
            let payloads: [Payload]
        }
        let schemaVersion: Int
        let accounts: [Account]
    }

    static func read(_ source: URL, account: Int64) throws -> Data {
        let access = source.startAccessingSecurityScopedResource()
        defer { if access { source.stopAccessingSecurityScopedResource() } }
        let handle = try FileHandle(forReadingFrom: source)
        defer { try? handle.close() }
        let inputLimit = 8 * 1024 * 1024
        guard let bytes = try handle.read(upToCount: inputLimit + 1), bytes.count <= inputLimit else {
            throw CocoaError(.fileReadTooLarge)
        }
        guard bytes.starts(with: [0x50, 0x4b, 0x03, 0x04]) else { return bytes }

        let fm = FileManager.default
        let directory = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try fm.createDirectory(at: directory, withIntermediateDirectories: false)
        defer { try? fm.removeItem(at: directory) }
        let package = directory.appendingPathComponent("input.zip")
        try bytes.write(to: package)
        guard let entries = SSZipArchive.getEntriesForFile(atPath: package.path), entries.count <= 256 else {
            throw CocoaError(.fileReadCorruptFile)
        }
        var sizes: [String: Int] = [:]
        for entry in entries {
            let path = String(entry.path.dropLast(entry.path.hasSuffix("/") ? 1 : 0))
            let components = path.split(separator: "/", omittingEmptySubsequences: false)
            guard !path.contains("\\"), !components.contains(where: { $0.isEmpty || $0 == "." || $0 == ".." }),
                  sizes[path] == nil, let size = Int(exactly: entry.uncompressedSize) else {
                throw CocoaError(.fileReadCorruptFile)
            }
            sizes[path] = size
        }

        func extract(_ storedPath: String, limit: Int, name: String) throws -> Data {
            let destination = directory.appendingPathComponent(name)
            guard let size = sizes[storedPath], size <= limit,
                  SSZipArchive.extractFileFromArchive(atPath: package.path, filePath: storedPath, toPath: destination.path) else {
                throw CocoaError(.fileReadCorruptFile)
            }
            let bytes = try Data(contentsOf: destination)
            guard bytes.count == size else { throw CocoaError(.fileReadCorruptFile) }
            return bytes
        }

        let manifest = try JSONDecoder().decode(Manifest.self, from: extract("manifest.json", limit: 64 * 1024, name: "manifest"))
        let matches = manifest.accounts.filter { $0.accountPeerId == account }
        let eventPath = "accounts/\(account)/events.json"
        guard manifest.schemaVersion == 2, matches.count == 1, let match = matches.first else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let descriptors = match.payloads.filter { $0.component == "canonicalEvents" }
        guard descriptors.count == 1, let events = descriptors.first,
              events.relativePath == eventPath, events.uncompressedBytes == sizes[eventPath] else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let payload = try extract(eventPath, limit: 4 * 1024 * 1024, name: "events")
        let digest = SHA256.hash(data: payload).map { String(format: "%02x", $0) }.joined()
        guard digest == events.sha256.lowercased() else { throw CocoaError(.fileReadCorruptFile) }
        return payload
    }
}
