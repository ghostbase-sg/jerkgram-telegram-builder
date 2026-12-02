import UIKit
import AvatarNode
import Display
import FastBlur
import SwiftSignalKit

private enum ProfileBackdropGeometry {
    static func textureSize(for viewport: CGSize) -> CGSize? {
        guard viewport.width.isFinite, viewport.height.isFinite, viewport.width > 0.0, viewport.height > 0.0 else { return nil }
        // Keep the longer edge bounded at 192 px. The shorter edge must fit the blur kernel.
        let longer = max(viewport.width, viewport.height)
        return CGSize(width: max(24.0, (viewport.width / longer * 192.0).rounded()),
                      height: max(24.0, (viewport.height / longer * 192.0).rounded()))
    }

    static func aspectFill(_ image: CGSize, into size: CGSize) -> CGRect? {
        guard image.width.isFinite, image.height.isFinite, image.width > 0.0, image.height > 0.0 else { return nil }
        let scale = max(size.width / image.width, size.height / image.height)
        let filled = CGSize(width: image.width * scale, height: image.height * scale)
        return CGRect(x: (size.width - filled.width) * 0.5, y: (size.height - filled.height) * 0.5,
                      width: filled.width, height: filled.height)
    }
}

/// One worker, with only the latest waiting request for each visible profile.
private final class ProfileBackdropRenderer {
    struct Request {
        let owner: ObjectIdentifier
        let image: UIImage
        let pixelSize: CGSize
        let dark: Bool
        let completion: (UIImage?) -> Void
    }

    static let shared = ProfileBackdropRenderer()
    private let queue = Queue(name: "JerkgramProfileBackdrop", qos: .userInitiated)
    private var running = false
    private var pending: [Request] = []

    func submit(_ request: Request) {
        assert(Thread.isMainThread)
        if !self.running {
            self.start(request)
        } else if let index = self.pending.firstIndex(where: { $0.owner == request.owner }) {
            self.pending[index] = request
        } else {
            self.pending.append(request)
        }
    }

    func cancel(owner: ObjectIdentifier) {
        assert(Thread.isMainThread)
        self.pending.removeAll { $0.owner == owner }
    }

    private func start(_ request: Request) {
        self.running = true
        self.queue.async {
            let image = Self.render(request)
            Queue.mainQueue().async {
                self.running = false
                if !self.pending.isEmpty {
                    self.start(self.pending.removeFirst())
                }
                request.completion(image)
            }
        }
    }

    private static func render(_ request: Request) -> UIImage? {
        let size = request.pixelSize
        guard let context = DrawingContext(size: size, scale: 1.0, clear: true) else { return nil }
        let source = request.image
        guard let rect = ProfileBackdropGeometry.aspectFill(source.size, into: size) else { return nil }
        context.withContext { cg in
            UIGraphicsPushContext(cg)
            source.draw(in: rect)
            UIGraphicsPopContext()
        }
        for _ in 0 ..< 2 {
            telegramFastBlurMore(Int32(size.width), Int32(size.height), Int32(context.bytesPerRow), context.bytes)
        }
        let tint = (request.dark ? UIColor.black : UIColor.white).withAlphaComponent(request.dark ? 0.32 : 0.22)
        context.withFlippedContext { cg in
            cg.setFillColor(tint.cgColor)
            cg.fill(CGRect(origin: .zero, size: size))
        }
        return context.generateImage()
    }
}

/// One visible profile owns the viewport, source observation and current texture.
final class JerkgramProfileBackdrop {
    private weak var avatar: AvatarNode?
    private weak var container: UIView?
    private let imageView = UIImageView(frame: .zero)
    private let ready: (Bool) -> Void
    private var source: UIImage?
    private var dark: Bool
    private var pixelSize = CGSize.zero
    private var generation: UInt64 = 0

    init(avatar: AvatarNode, container: UIView, dark: Bool, ready: @escaping (Bool) -> Void) {
        self.avatar = avatar
        self.container = container
        self.dark = dark
        self.ready = ready
        self.imageView.contentMode = .scaleAspectFill
        self.imageView.clipsToBounds = true
        self.imageView.isUserInteractionEnabled = false
        self.imageView.accessibilityElementsHidden = true
        self.imageView.autoresizingMask = [.flexibleWidth, .flexibleHeight]

        avatar.displayedAvatarImageUpdated = { [weak self] image in self?.updateSource(image) }
        self.updateSource(avatar.displayedAvatarImage)
    }

    func setContainer(_ container: UIView) {
        self.container = container
        self.attachIfReady()
    }

    func updateViewport(size: CGSize) {
        guard let pixelSize = ProfileBackdropGeometry.textureSize(for: size), self.pixelSize != pixelSize else { return }
        self.pixelSize = pixelSize
        self.requestFrame()
    }

    func updateAppearance(dark: Bool) {
        guard self.dark != dark else { return }
        self.dark = dark
        self.requestFrame()
    }

    private func updateSource(_ image: UIImage?) {
        guard self.source !== image else { return }
        self.source = image
        self.imageView.image = nil
        self.imageView.removeFromSuperview()
        self.ready(false)
        self.requestFrame()
    }

    private func requestFrame() {
        self.generation &+= 1
        let generation = self.generation
        let owner = ObjectIdentifier(self)
        let renderer = ProfileBackdropRenderer.shared
        guard let source = self.source, self.pixelSize != .zero else {
            renderer.cancel(owner: owner)
            return
        }
        renderer.submit(ProfileBackdropRenderer.Request(owner: owner, image: source, pixelSize: self.pixelSize, dark: self.dark,
            completion: { [weak self] image in
                guard let self, self.generation == generation, let image else { return }
                self.imageView.image = image
                self.attachIfReady()
                self.ready(true)
            }))
    }

    private func attachIfReady() {
        guard self.imageView.image != nil, let container = self.container, self.imageView.superview !== container else { return }
        self.imageView.frame = container.bounds
        container.insertSubview(self.imageView, at: 0)
    }

    deinit {
        ProfileBackdropRenderer.shared.cancel(owner: ObjectIdentifier(self))
        self.avatar?.displayedAvatarImageUpdated = nil
        self.imageView.removeFromSuperview()
    }
}
