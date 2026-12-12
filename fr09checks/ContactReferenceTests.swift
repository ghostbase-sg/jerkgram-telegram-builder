// Compile with the production JerkgramContactReference.swift source.
// Test input normalization only. No account, resolver, UI or network access.
@main
struct ContactReferenceTests {
    static func main() {
        for mention in ["42", "@42", "id42", "@id42", " @ID0042\n", "iD42"] {
            precondition(JerkgramContactReference.mentionURL(mention) == "https://t.me/@id42", mention)
        }
        for mention in ["", "@", "id", "@id", "@id_42", "@user42", "@id 42", "@@42", "42a",
                        "0", "-1", "+42", "４２", "٤٢", "72057594037927936", "9223372036854775808"] {
            precondition(JerkgramContactReference.mentionURL(mention) == nil, mention)
        }
        let maxId = "72057594037927935"
        precondition(JerkgramContactReference.mentionURL(maxId) == "https://t.me/@id" + maxId)
        precondition(JerkgramContactReference.openMessagePath(userId: maxId) == "/@id" + maxId)
        for value in ["42", "0042", "+42"] {
            precondition(JerkgramContactReference.openMessagePath(userId: value) == "/@id42", value)
        }
        precondition(JerkgramContactReference.openMessagePath(userId: nil) == nil)
        for value in ["", " 42", "42 ", "id42", "@42", "42.0", "0", "-1", "４２",
                      "72057594037927936", "9223372036854775807", "9223372036854775808"] {
            precondition(JerkgramContactReference.openMessagePath(userId: value) == nil, value)
        }
        print("Contact reference normalization passed")
    }
}
