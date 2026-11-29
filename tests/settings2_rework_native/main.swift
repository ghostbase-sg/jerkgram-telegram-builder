import Foundation

// Native fixtures execute the actual Foundation-only formatter and URI builder.
let data = PresentationDateTimeFormat(groupingSeparator: " ", decimalSeparator: ",")
precondition(JerkgramLocalBalancePresentation.formattedAmount(raw: "1234567.123456789", dateTimeFormat: data) == "1 234 567,123456789")
precondition(JerkgramLocalBalancePresentation.formattedAmount(raw: "9223372036854775807", dateTimeFormat: data) == "9 223 372 036 854 775 807")
precondition(JerkgramLocalBalancePresentation.summary(enabled: false, raw: "0", dateTimeFormat: data, languageCode: "ru") == "Отключено")
let gram = URLComponents(url: JerkgramDonationCurrency.gram.transferURL, resolvingAgainstBaseURL: false)!
let usdt = URLComponents(url: JerkgramDonationCurrency.usdt.transferURL, resolvingAgainstBaseURL: false)!
precondition(gram.scheme == "ton" && gram.host == "transfer" && gram.path == "/" + JerkgramDonationCurrency.recipient)
precondition(gram.queryItems == nil)
precondition(usdt.path == gram.path && usdt.queryItems == [URLQueryItem(name: "jetton", value: JerkgramDonationCurrency.usdtMaster)])
precondition(usdt.queryItems?.allSatisfy { $0.name != "amount" && $0.name != "bin" } == true)
print("PASS actual rework balance grouping/full precision/OFF state and native/jetton wallet URL builders")
// External launch must never resolve to Telegram's own ton:// handler.
for currency in [JerkgramDonationCurrency.gram, .usdt] {
    let targets = currency.externalWalletURLs
    precondition(targets.count == 4)
    for target in targets {
        let parts = URLComponents(url: target.url, resolvingAgainstBaseURL: false)!
        precondition(parts.scheme != "ton")
        precondition(parts.path.hasSuffix("/" + JerkgramDonationCurrency.recipient))
        precondition(parts.queryItems == (currency == .usdt ? [URLQueryItem(name: "jetton", value: JerkgramDonationCurrency.usdtMaster)] : nil))
        precondition(target.universalOnly == (parts.scheme == "https"))
    }
}
print("PASS external Tonkeeper/Keeper aliases preserve recipient/currency with no amount or internal ton route")
