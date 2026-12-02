import UIKit
import AvatarNode
import Display
import FastBlur
import SwiftSignalKit
import TelegramCore

/// The profile owns one view and one optional baked texture while the surface is visible.
final class JerkgramProfileBackdrop {
    private weak var avatar: AvatarNode?
    private weak var header: PeerInfoHeaderNode?
    private let imageView = UIImageView(frame: .zero)
    private var effect: UIVisualEffectView?
    private var source: UIImage?
    private var preview: UIImage?
    private let render = MetaDisposable()
    private var dark: Bool
    private var mode: JerkgramProfileMaterialMode

    init(avatar: AvatarNode, header: PeerInfoHeaderNode, dark: Bool, mode: JerkgramProfileMaterialMode) {
        self.avatar = avatar
        self.header = header
        self.dark = dark
        self.mode = mode
        self.imageView.contentMode = .scaleAspectFill
        self.imageView.clipsToBounds = true
        self.imageView.isUserInteractionEnabled = false
        self.imageView.accessibilityElementsHidden = true
        self.imageView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        self.imageView.layer.zPosition = 1

        avatar.displayedAvatarImageUpdated = { [weak self] image in
            self?.updateSource(image)
        }
        self.updateSource(avatar.displayedAvatarImage)
    }

    private func updateSource(_ image: UIImage?) {
        guard self.source !== image else { return }
        self.source = image
        self.preview = nil
        self.render.set(nil)
        self.updateSurface()
    }

    private func updateSurface() {
        guard let source = self.source, let header = self.header else {
            self.header?.jerkgramAvatarMaterialView = nil
            self.imageView.image = nil
            self.effect?.removeFromSuperview()
            self.effect = nil
            return
        }

        let tint = (self.dark ? UIColor.black : UIColor.white).withAlphaComponent(self.dark ? 0.32 : 0.22)
        switch self.mode {
        case .live:
            self.render.set(nil)
            self.imageView.image = source
            if self.effect == nil {
                let effect = UIVisualEffectView(effect: nil)
                effect.frame = self.imageView.bounds
                effect.autoresizingMask = [.flexibleWidth, .flexibleHeight]
                self.imageView.addSubview(effect)
                self.effect = effect
            }
            self.effect?.effect = UIBlurEffect(style: self.dark ? .systemMaterialDark : .systemMaterialLight)
        case .preblurred:
            self.effect?.removeFromSuperview()
            self.effect = nil
            if let preview = self.preview {
                self.imageView.image = preview
            } else {
                self.imageView.image = nil
                header.jerkgramAvatarMaterialView = nil
                guard let image = source.cgImage else { return }
                let dark = self.dark
                let signal: Signal<UIImage?, NoError> = deferred {
                    // Material is low frequency. Two FastBlur passes need only a small, square RGBA input.
                    let size = CGSize(width: 128.0, height: 128.0)
                    guard let context = DrawingContext(size: size, scale: 1.0, clear: true) else { return .single(nil) }
                    context.withFlippedContext { cg in
                        cg.draw(image, in: CGRect(origin: .zero, size: size))
                    }
                    for _ in 0 ..< 2 {
                        telegramFastBlurMore(128, 128, Int32(context.bytesPerRow), context.bytes)
                    }
                    context.withFlippedContext { cg in
                        cg.setFillColor(tint.cgColor)
                        cg.fill(CGRect(origin: .zero, size: size))
                    }
                    return .single(context.generateImage())
                }
                self.render.set((signal |> runOn(Queue.concurrentDefaultQueue()) |> deliverOnMainQueue).start(next: { [weak self] preview in
                    guard let self, self.source === source, self.dark == dark, self.mode == .preblurred,
                          let preview, let header = self.header else { return }
                    self.preview = preview
                    self.imageView.image = preview
                    if header.jerkgramAvatarMaterialView !== self.imageView {
                        header.jerkgramAvatarMaterialView = self.imageView
                    }
                }))
                return
            }
        }

        if header.jerkgramAvatarMaterialView !== self.imageView {
            header.jerkgramAvatarMaterialView = self.imageView
        }
    }

    func updateAppearance(dark: Bool, mode: JerkgramProfileMaterialMode) {
        guard self.dark != dark || self.mode != mode else { return }
        if self.dark != dark { self.preview = nil }
        self.dark = dark
        self.mode = mode
        self.render.set(nil)
        self.updateSurface()
    }

    deinit {
        self.render.dispose()
        self.avatar?.displayedAvatarImageUpdated = nil
        self.header?.jerkgramAvatarMaterialView = nil
    }
}
