import Foundation

let stock = JerkgramSponsoredContentSettings.defaults
precondition(stock.includes(isSponsored: true))
precondition(stock.includes(isSponsored: false))

let hidden = JerkgramSponsoredContentSettings(hideSponsoredContent: true)
precondition(!hidden.includes(isSponsored: true))
precondition(hidden.includes(isSponsored: false))

let encoded = try JSONEncoder().encode(hidden)
let decoded = try JSONDecoder().decode(JerkgramSponsoredContentSettings.self, from: encoded)
precondition(decoded == hidden)
print("Portable Swift sponsored policy: 5 checks passed")
