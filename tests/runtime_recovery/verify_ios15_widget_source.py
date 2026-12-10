#!/usr/bin/env python3
"""Regression gate over the actual platform boundary, not iOS runtime proof."""
from pathlib import Path
import re,sys
root=Path(sys.argv[1])
p=root/'submodules/TelegramUI/Components/MessageWidget/MessageWidget/Sources/MessageWidgetExtensionHost.swift'
s=p.read_text()
actor=s.split('private actor WidgetExtensionConnector {',1)[1].split('    init(launches:',1)[0]
connection=s.split('private final class WidgetExtensionConnection:',1)[1].split('    var isInterrupted:',1)[0]
assert 'private var identity: Any?' in actor,'weak-linked identity is still in actor layout'
for name in ('AppExtensionIdentity','AppExtensionProcess','XPCSession'):
    # inspect stored declarations, not explanatory comments
    assert not re.search(r'^\s*private (?:let|var) [^\n]*:\s*'+name,actor+'\n'+connection,re.M),name
assert 'private let sendRequest: (WidgetExtensionRequest) async throws -> WidgetExtensionReply' in connection
assert 'private let closeSession: () -> Void' in connection
assert 'if let identity = self.identity as? AppExtensionIdentity' in s
assert s.count('@available(iOS 26.0, *)\nprivate actor WidgetExtensionConnector')==1
assert s.count('@available(iOS 26.0, *)\nprivate final class WidgetExtensionConnection')==1
for phrase in ('let process = try await AppExtensionProcess','let session = try process.makeXPCSession()',
               'try session.activate()','try session.send(request, replyHandler:',
               'session.cancel(reason: "widget runtime connection closed")','process.invalidate()',
               'try await self.sendRequest(request)','self.closeSession()','self.closed.setIfUnset()'):
    assert phrase in s,phrase
assert 'self.session.' not in s and 'self.process.' not in s
print('PASS: weak platform types excluded from eager class layout; real iOS26 transport and close semantics retained')
