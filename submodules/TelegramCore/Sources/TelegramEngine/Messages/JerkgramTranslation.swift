import Foundation
import Postbox
import SwiftSignalKit

public extension Account {
    var jerkgramEnhancedTranslationEnabled: Bool {
        guard let settings = self.jerkgramPrivacy.snapshot else { return false }
        return settings[.localPremium] && settings[.enhancedTranslation]
    }

    var jerkgramOnDeviceTranslationEnabled: Bool {
        guard let settings = self.jerkgramPrivacy.snapshot else { return false }
        return settings[.localPremium] && settings[.enhancedTranslation] && settings[.onDeviceTranslation]
    }

    func jerkgramTranslateChatMessages(_ messageIds: [MessageId], fromLang: String?, toLang: String) -> Signal<Never, TranslationError> {
        return _internal_translateJerkgramMessages(account: self, messageIds: messageIds, fromLang: fromLang, toLang: toLang)
        |> ignoreValues
    }

    func jerkgramTranslateText(_ text: String, entities: [MessageTextEntity] = [], fromLang: String?, toLang: String, localOnly: Bool) -> Signal<(String, [MessageTextEntity]), TranslationError> {
        let (settings, revision) = self.jerkgramPrivacy.translationPolicy
        guard let settings, !text.isEmpty else { return .fail(.generic) }
        guard text.utf8.count <= 128 * 1024 else { return .fail(.textTooLong) }
        if fromLang == toLang { return .single((text, entities)) }
        let host = engineExperimentalInternalTranslationService
        let route = JerkgramTranslationRoute.choose(master: settings[.localPremium], enhanced: settings[.enhancedTranslation], onDevice: localOnly || settings[.onDeviceTranslation], localHost: host != nil, source: fromLang)
        let result: Signal<(String, [MessageTextEntity]), TranslationError>
        switch route {
        case .local:
            guard let host, let fromLang else { return .fail(.generic) }
            result = host.translateOnDevice(texts: [AnyHashable(0): text], fromLang: fromLang, toLang: toLang, allowDownloads: true)
            |> castError(TranslationError.self)
            |> mapToSignal { values in
                guard let text = values?[AnyHashable(0)] else { return .fail(.generic) }
                return .single((text, []))
            }
        case .enhancedCloud:
            guard !localOnly else { return .fail(.generic) }
            result = _internal_translateTexts(network: self.network, texts: [(text, entities)], toLang: toLang)
            |> mapToSignal { values in
                guard let first = values.first else { return .fail(.generic) }
                return .single(first)
            }
        case .native, .unavailable:
            return .fail(.generic)
        }
        return translateWithPolicy(result, account: self, revision: revision)
    }
}

private func translateWithPolicy<T>(_ signal: Signal<T, TranslationError>, account: Account, revision: UInt64) -> Signal<T, TranslationError> {
    return Signal { subscriber in
        let disposables = DisposableSet()
        disposables.add((account.jerkgramPrivacySettings
        |> filter { _ in account.jerkgramPrivacy.translationPolicy.1 != revision }
        |> take(1)).start(next: { _ in
            subscriber.putError(.generic)
            disposables.dispose()
        }))
        if account.jerkgramPrivacy.translationPolicy.1 == revision {
            disposables.add(signal.start(next: { value in
                if account.jerkgramPrivacy.translationPolicy.1 == revision { subscriber.putNext(value) }
            }, error: subscriber.putError, completed: {
                if account.jerkgramPrivacy.translationPolicy.1 == revision {
                    subscriber.putCompletion()
                } else {
                    subscriber.putError(.generic)
                }
            }))
        }
        return disposables
    }
}

private struct JerkgramLocalTranslationMessage {
    let source: Message
    let parts: [(String, [MessageTextEntity])]
    let optionCount: Int
    let hasSolution: Bool

    init?(_ source: Message) {
        self.source = source
        if let poll = source.media.first as? TelegramMediaPoll {
            self.parts = [(poll.text, poll.textEntities)] + poll.options.map { ($0.text, $0.entities) } + (poll.results.solution.map { [($0.text, $0.entities)] } ?? [])
            self.optionCount = poll.options.count
            self.hasSolution = poll.results.solution != nil
        } else {
            // A rich message requires its own structured representation.
            guard !source.attributes.contains(where: { $0 is RichTextMessageAttribute }) else { return nil }
            let transcription = source.attributes.compactMap { $0 as? AudioTranscriptionMessageAttribute }.first
            let text = transcription.flatMap { !$0.isPending && !$0.text.isEmpty ? $0.text : nil } ?? source.text
            guard !text.isEmpty else { return nil }
            let entities = text == source.text ? source.attributes.compactMap { $0 as? TextEntitiesMessageAttribute }.first?.entities ?? [] : []
            self.parts = [(text, entities)]
            self.optionCount = 0
            self.hasSolution = false
        }
    }
}

func _internal_translateJerkgramMessages(account: Account, messageIds: [MessageId], fromLang: String?, toLang: String) -> Signal<Void, TranslationError> {
    let (settings, revision) = account.jerkgramPrivacy.translationPolicy
    let host = engineExperimentalInternalTranslationService
    guard let settings else { return .fail(.generic) }
    let route = JerkgramTranslationRoute.choose(master: settings[.localPremium], enhanced: settings[.enhancedTranslation], onDevice: settings[.onDeviceTranslation], localHost: host != nil, source: fromLang)
    guard route == .local || route == .enhancedCloud else { return .fail(.generic) }
    guard fromLang != toLang, !messageIds.isEmpty else { return .single(()) }
    var uniqueIds = Set<MessageId>()
    let ids = messageIds.filter { uniqueIds.insert($0).inserted }
    let byteLimit = 128 * 1024

    func translateBatch(_ messages: [JerkgramLocalTranslationMessage]) -> Signal<Bool, TranslationError> {
        var request: [(String, [MessageTextEntity])] = []
        let indices = messages.map { message in
            message.parts.map { part -> Int? in
                guard !part.0.isEmpty else { return nil }
                request.append(part)
                return request.count - 1
            }
        }
        guard !request.isEmpty else { return .single(false) }
        let translated: Signal<[(String, [MessageTextEntity])], TranslationError>
        if route == .local, let host, let fromLang {
            let texts = Dictionary(uniqueKeysWithValues: request.enumerated().map { (AnyHashable($0.offset), $0.element.0) })
            let count = request.count
            translated = host.translateOnDevice(texts: texts, fromLang: fromLang, toLang: toLang, allowDownloads: false)
            |> castError(TranslationError.self)
            |> mapToSignal { values in
                guard let values, values.count == count else { return .fail(.generic) }
                let ordered: [(String, [MessageTextEntity])] = (0..<count).compactMap { index in values[AnyHashable(index)].map { ($0, []) } }
                guard ordered.count == count else { return .fail(.generic) }
                return .single(ordered)
            }
        } else if route == .enhancedCloud {
            let count = request.count
            translated = _internal_translateTexts(network: account.network, texts: request, toLang: toLang)
            |> mapToSignal { values in
                guard values.count == count else { return .fail(.generic) }
                return .single(values)
            }
        } else {
            return .fail(.generic)
        }
        return translated
        |> mapToSignal { result -> Signal<Bool, TranslationError> in
            return account.postbox.transaction { transaction -> Bool in
                guard account.jerkgramPrivacy.translationPolicy.1 == revision else { return false }
                var complete = true
                for (message, keys) in zip(messages, indices) {
                    guard let current = transaction.getMessage(message.source.id),
                          current.stableVersion == message.source.stableVersion,
                          current.text == message.source.text else { complete = false; continue }
                    let values = keys.enumerated().map { index, key -> (String, [MessageTextEntity]) in
                        if let key { return result[key] }
                        return message.parts[index]
                    }
                    guard let first = values.first else { complete = false; continue }
                    let options = values.dropFirst().prefix(message.optionCount).map {
                        TranslationMessageAttribute.Additional(text: $0.0, entities: $0.1)
                    }
                    let solution = message.hasSolution ? values.last.map { TranslationMessageAttribute.Additional(text: $0.0, entities: $0.1) } : nil
                    let attribute = TranslationMessageAttribute(text: first.0, entities: first.1, additional: options, pollSolution: solution, toLang: toLang)
                    transaction.updateMessage(current.id, update: { current in
                        let attributes = current.attributes.filter { !($0 is TranslationMessageAttribute) } + [attribute]
                        return .update(StoreMessage(id: current.id, customStableId: nil, globallyUniqueId: current.globallyUniqueId, groupingKey: current.groupingKey, threadId: current.threadId, timestamp: current.timestamp, flags: StoreMessageFlags(current.flags), tags: current.tags, globalTags: current.globalTags, localTags: current.localTags, forwardInfo: current.forwardInfo.flatMap(StoreMessageForwardInfo.init), authorId: current.author?.id, text: current.text, attributes: attributes, media: current.media))
                    })
                }
                return complete
            }
            |> castError(TranslationError.self)
        }
    }

    func process(_ offset: Int, complete: Bool) -> Signal<Void, TranslationError> {
        guard account.jerkgramPrivacy.translationPolicy.1 == revision else { return .fail(.generic) }
        guard offset < ids.count else { return complete ? .single(()) : .fail(.generic) }
        let end = min(offset + 64, ids.count)
        return account.postbox.transaction { transaction -> [JerkgramLocalTranslationMessage] in
            return ids[offset..<end].compactMap { id in
                guard let message = transaction.getMessage(id) else { return nil }
                if route == .enhancedCloud {
                    guard id.peerId.namespace != Namespaces.Peer.SecretChat, !message.flags.contains(.CopyProtected),
                          let peer = transaction.getPeer(id.peerId), !EnginePeer(peer).isCopyProtectionEnabled else { return nil }
                    if let cached = transaction.getPeerCachedData(peerId: id.peerId) as? CachedUserData,
                       cached.flags.contains(.copyProtectionEnabled) || cached.flags.contains(.myCopyProtectionEnabled) { return nil }
                }
                return JerkgramLocalTranslationMessage(message)
            }
        }
        |> castError(TranslationError.self)
        |> deliverOn(Queue.concurrentDefaultQueue())
        |> mapToSignal { messages -> Signal<Void, TranslationError> in
            guard account.jerkgramPrivacy.translationPolicy.1 == revision else { return .fail(.generic) }
            let encoder = JSONEncoder()
            var batches: [[JerkgramLocalTranslationMessage]] = []
            var batch: [JerkgramLocalTranslationMessage] = []
            var usedBytes = 0
            var complete = complete && messages.count == end - offset
            for message in messages {
                let length = message.parts.reduce(0) { $0 + $1.0.utf8.count + ((try? encoder.encode($1.1).count) ?? byteLimit + 1) }
                guard length <= byteLimit else { complete = false; continue }
                if usedBytes + length > byteLimit {
                    batches.append(batch)
                    batch = []
                    usedBytes = 0
                }
                batch.append(message)
                usedBytes += length
            }
            if !batch.isEmpty { batches.append(batch) }
            func send(_ index: Int, complete: Bool) -> Signal<Void, TranslationError> {
                guard account.jerkgramPrivacy.translationPolicy.1 == revision else { return .fail(.generic) }
                guard index < batches.count else { return process(end, complete: complete) }
                return translateBatch(batches[index])
                |> `catch` { _ -> Signal<Bool, TranslationError> in .single(false) }
                |> mapToSignal { committed in send(index + 1, complete: complete && committed) }
            }
            return send(0, complete: complete)
        }
    }
    return translateWithPolicy(process(0, complete: true), account: account, revision: revision)
}
