import UIKit
import AvatarNode

/// One screen owns this material and borrows only the avatar image already decoded by Telegram.
final class JerkgramProfileBackdrop {
    private weak var avatar: AvatarNode?
    private weak var header: PeerInfoHeaderNode?
    private var imageView: UIImageView?
    private var materialView: UIVisualEffectView?
    private var dark: Bool

    init(avatar: AvatarNode, header: PeerInfoHeaderNode, dark: Bool) {
        self.avatar = avatar
        self.header = header
        self.dark = dark
        avatar.displayedAvatarImageUpdated = { [weak self] image in
            self?.update(image)
        }
        self.update(avatar.unroundedImage ?? avatar.imageNode.image)
    }

    private func update(_ image: UIImage?) {
        guard let image, let header = self.header else {
            self.header?.jerkgramAvatarMaterialView = nil
            self.imageView = nil
            self.materialView = nil
            return
        }
        if let imageView = self.imageView {
            imageView.image = image
        } else {
            let imageView = UIImageView(frame: .zero)
            imageView.image = image
            imageView.contentMode = .scaleAspectFill
            imageView.clipsToBounds = true
            imageView.isUserInteractionEnabled = false
            imageView.accessibilityElementsHidden = true
            imageView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            // Borrow the visible native cover dimensions, avoiding the tall offscreen banner canvas.
            imageView.layer.zPosition = 1

            let material = UIVisualEffectView(effect: UIBlurEffect(style: self.dark ? .systemMaterialDark : .systemMaterialLight))
            material.frame = imageView.bounds
            material.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            imageView.addSubview(material)
            header.jerkgramAvatarMaterialView = imageView
            self.imageView = imageView
            self.materialView = material
        }
    }

    func updateAppearance(dark: Bool) {
        guard self.dark != dark else { return }
        self.dark = dark
        self.materialView?.effect = UIBlurEffect(style: dark ? .systemMaterialDark : .systemMaterialLight)
    }

    deinit {
        self.avatar?.displayedAvatarImageUpdated = nil
        self.header?.jerkgramAvatarMaterialView = nil
    }
}
