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

extension ChatControllerImpl {
    func openJerkgramDeletedMessages(peerId: PeerId) {
        let thread: Int64?
        if case let .replyThread(message) = self.chatLocation {
            thread = message.threadId
        } else {
            thread = nil
        }
        let _ = (self.context.account.jerkgramArchivedMessages(peerId: peerId, threadId: thread)
        |> deliverOnMainQueue).startStandalone(next: { [weak self] records in
            guard let self, self.chatLocation.peerId == peerId else { return }
            let entries = records.filter { $0.kind == .deletion }
            let data = self.presentationData
            let russian = data.strings.baseLanguageCode == "ru"
            let sheet = ActionSheetController(presentationData: data)
            var items: [ActionSheetItem] = []
            if entries.isEmpty {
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
        if record.media != nil {
            actions.append(TextAlertAction(type: .genericAction, title: russian ? "Открыть медиа" : "Open retained media", action: { [weak self] in
                guard let self else { return }
                let _ = (self.context.account.jerkgramArchivedMedia(peerId: peerId, record: record)
                |> deliverOnMainQueue).startStandalone(next: { [weak self] bytes in
                    guard let self, let bytes, self.chatLocation.peerId == peerId else { return }
                    let controller = UIActivityViewController(activityItems: [bytes], applicationActivities: nil)
                    controller.popoverPresentationController?.sourceView = self.view
                    self.present(controller, animated: true)
                })
            }))
        }
        if self.context.account.jerkgramQuotesDeletedMessages, !record.text.isEmpty {
            actions.append(TextAlertAction(type: .genericAction, title: russian ? "Цитировать" : "Quote in composer", action: { [weak self] in
                guard let self, self.chatLocation.peerId == peerId, self.context.account.jerkgramQuotesDeletedMessages else { return }
                self.updateChatPresentationInterfaceState(interactive: true, saveInterfaceState: true) { state in
                    let draft = NSMutableAttributedString(attributedString: state.interfaceState.effectiveInputState.inputText)
                    let quote = (draft.length == 0 ? "" : "\n\n") + "↪ " + String(record.text.prefix(160))
                    guard draft.length + quote.utf16.count <= 4096 else { return state }
                    draft.append(NSAttributedString(string: quote))
                    return state.updatedInterfaceState { $0.withUpdatedEffectiveInputState(ChatTextInputState(inputText: draft)) }
                }
            }))
        }
        actions.append(TextAlertAction(type: .defaultAction, title: data.strings.Common_OK, action: {}))
        self.present(textAlertController(context: self.context, title: stringForDate(timestamp: Int32(clamping: record.timestamp), strings: data.strings),
            text: record.text, actions: actions, actionLayout: .vertical), in: .window(.root))
    }
}

private extension ChatControllerImpl {
    func importJerkgramArchive() {
        let account = self.context.account
        let picker = legacyICloudFilePicker(theme: self.presentationData.theme) { [weak self] urls in
            guard let url = urls.first else { return }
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
