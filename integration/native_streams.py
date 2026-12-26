"""Reconcile intact XCTest events embedded in a split Postbox diagnostic."""
from collections import Counter
import xml.etree.ElementTree as ET


SQL = 'SQL error 1: no such table: t19 on SQL'
PREFIX = '\nGenerated test.log (if the file is not UTF-8, then this may be unreadable):\n'
MODULE = 'submodules_TelegramCore_TelegramCoreChecksLib'
WRAPPER = 'submodules/TelegramCore/TelegramCoreChecks'


def separate(receipts, raw, root):
    """Only join the two parts of SQL. Never join or edit an XCTest event."""
    require = receipts.require
    streams = list(root.iter('system-out'))
    require(len(streams) == 1 and not list(root.iter('system-err'))
            and streams[0].text == PREFIX + raw + '      ', 'different original test streams')
    lines = raw.split('\n')
    counts = Counter(lines)
    spans = []
    for i, line in enumerate(lines):
        prefix, token, body = line.partition('Test Case ')
        if not token or not prefix:
            continue
        event = token + body
        suffix = SQL[len(prefix):]
        require(prefix.startswith('SQL ') and SQL.startswith(prefix) and suffix and counts[suffix] == 1
                and receipts.APPLE.fullmatch(event), 'ambiguous SQL fragments')
        # stdout may flush the rest of the line after the suite summaries.
        # The entire intervening stream must consist of complete XCTest lines.
        j = i + 1
        while j < len(lines) and lines[j] != suffix:
            item = lines[j]
            require(receipts.APPLE.fullmatch(item) or receipts.SUITE.fullmatch(item)
                    or receipts.SUMMARY.fullmatch(item.strip()), 'interrupted SQL fragment')
            j += 1
        require(j < len(lines) and prefix + lines[j] == SQL, 'missing SQL suffix')
        lines[i], lines[j] = event, SQL
        spans.append((i+1, j+1))
    require(spans, 'no complete split diagnostic')
    parsed = '\n'.join(lines)
    streams[0].text = PREFIX + parsed + '      '
    print('Postbox SQL fragments at original test.log lines', spans, flush=True)
    return parsed


def receipt(checks, group, log, xml, required, *, module=None, wrapper=None, report=None, swift_suite=None):
    def ordinary():
        return checks.apple(group, log, xml, required, module=module, wrapper=wrapper,
                            report=report, swift_suite=swift_suite)
    if group != 'TelegramCore' or module != MODULE or wrapper != WRAPPER or report is not None or swift_suite is not None:
        return ordinary()
    raw = log.read_text()
    for line in raw.splitlines():
        checks.require(not (line.startswith('SQL ') and line != SQL and SQL.startswith(line)),
                       'incomplete SQL diagnostic')
        checks.require('Test Suite ' not in line or line.startswith('Test Suite '), 'split XCTest suite')
    if not any('Test Case ' in line and not line.startswith('Test Case ') for line in raw.splitlines()):
        return ordinary()
    data = xml.read_text()
    checks.require(required and len(set(required)) == len(required) and log.is_file() and xml.is_file()
                   and '<!DOCTYPE' not in data and '<!ENTITY' not in data, 'invalid test receipt')
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError('malformed TelegramCore XML') from error
    parsed = separate(checks, raw, root)
    order = checks.events(parsed, dict.fromkeys(required, 'passed'), apple=True, module=module)
    checks.xml_cases(root, order, wrapper)
    return sorted(required)
