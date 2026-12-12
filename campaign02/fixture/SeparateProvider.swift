public struct Quantity {
    public let value: Int
    public init(_ value: Int) { self.value = value }
}
public func quantity(_ input: Int) -> Quantity {
    return Quantity(input + 2)
}
