import Provider
import NativeBridge
public func evaluate(_ input: Int) -> Int {
    return Int(quantity(input).value) + Int(jg_native_value(5))
}
