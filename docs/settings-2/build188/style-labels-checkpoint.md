# Style labels: original selection owner, attributed data

Native ItemListCheckboxItem retains its entire original geometry, checked glyph/tint, accessibility, neighbors, handlers and animations. It has no original attributed-title input, unlike native ItemListDisclosureItem, so a nil-default attributedTitle data parameter supplies the existing Jerkgram formatted name to the existing native TextNode title layout. Default callers use exactly the prior NSAttributedString construction. Native plain title remains the accessibility label.

Only send-style option construction passes the existing ghostBaseSendStyleAttributedText output using current list font size/color. Original right checked indicator and grouped layout from187 remain; no text checkmark or replacement row. Existing formatter and actual send transformation are unchanged; EnqueueMessage is parent-hash protected. Source verification only; all styles/spoiler/large text need native compile/device acceptance.
