import UIKit
import XCTest
import SwiftSignalKit
import Display

final class ImageNodeFrameTests: XCTestCase {
    func testFramePayloadArrivesOnMainWithCorrespondingImageAndRejectsLateFrame() throws {
        XCTAssertTrue(Thread.isMainThread)
        let node = ImageNode()
        let image = try XCTUnwrap(generateImage(CGSize(width: 4, height: 4), contextGenerator: { size, context in
            context.setFillColor(UIColor.red.cgColor)
            context.fill(CGRect(origin: .zero, size: size))
        }))
        let frames = ValuePipe<(UIImage?, Int)>()
        var isCurrent = true
        var installed: [Int] = []
        node.setSignal(frames.signal(), image: { $0.0 }, isCurrent: { isCurrent }, didApply: { frame in
            XCTAssertTrue(Thread.isMainThread)
            if let source = frame.0 {
                XCTAssertTrue((node.contents as AnyObject?) === source.cgImage)
            }
            installed.append(frame.1)
        })
        defer { node.clearContents() }

        frames.putNext((image, 1))
        frames.putNext((nil, 2))
        isCurrent = false
        frames.putNext((image, 3))
        XCTAssertEqual(installed, [1, 2])
    }

    func testNativeSignalRetainsImageOnNilAndCancelsReplacedSource() throws {
        XCTAssertTrue(Thread.isMainThread)
        let node = ImageNode()
        let first = try XCTUnwrap(Self.image(.red))
        let second = try XCTUnwrap(Self.image(.blue))
        let oldSource = ValuePipe<UIImage?>()
        var received: [UIImage?] = []
        node.contentUpdated = { received.append($0) }
        node.setSignal(oldSource.signal())
        defer { node.clearContents() }

        oldSource.putNext(first)
        oldSource.putNext(nil)
        XCTAssertEqual(received.count, 1)
        XCTAssertTrue((node.contents as AnyObject?) === first.cgImage)

        node.setSignal(.single(second))
        oldSource.putNext(first)
        XCTAssertEqual(received.count, 2)
        XCTAssertTrue((node.contents as AnyObject?) === second.cgImage)
    }

    private static func image(_ color: UIColor) -> UIImage? {
        return generateImage(CGSize(width: 4, height: 4), contextGenerator: { size, context in
            context.setFillColor(color.cgColor)
            context.fill(CGRect(origin: .zero, size: size))
        })
    }
}
