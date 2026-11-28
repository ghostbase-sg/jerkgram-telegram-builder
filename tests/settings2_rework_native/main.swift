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
