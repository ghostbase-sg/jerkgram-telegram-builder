// Standalone simulator fixture. Linked only by native_frames.py, never by Telegram.
// Production Core, LyricsPane, TideLineCell, TideBackdrop and Display compile unedited.
import UIKit
import CoreText
import Display
import TelegramUIPreferences

final class TelegramSession {
    struct Desk {
        struct Permission { let automated = false }
        let permission = Permission()
        let contentRevision = 1
        let restoring = false
        let track: Int? = 1
    }
    let desk = Desk()
    let version = 1
    let shift = 0.0
    let message = ""
    let mayReadLyrics = true
    let fetching = false
    let loading = false
    let clock = PlaybackClock(timestamp: 0, generation: 0, rate: 1, duration: 30, playing: true)
    let score: Score?
    var lyrics: Lyrics? { score.map { Lyrics.timed($0) } }

    init() {
        let phrases = ["Северный ветер", "Тихая набережная", "Ещё один поворот",
                       "Длинная строка для проверки переноса слов", "Café déjà vu",
                       "Мягкий свет", "Österreich · Zürich", "Чай и тёплый плед",
                       "Мост через реку", "Край окна", "Обратный путь"]
        var lines = [LyricLine]()
        for (index, text) in phrases.enumerated() {
            let time = Double(index) * 1.45
            let pieces = text.components(separatedBy: " ")
            let length = 1.45 / Double(pieces.count)
            var words = [LyricLine.Word]()
            var offset = 0
            for (i, piece) in pieces.enumerated() {
                let range = NSRange(location: offset, length: piece.utf16.count)
                words.append(.init(start: time + Double(i) * length, end: time + Double(i + 1) * length, range: range))
                offset = NSMaxRange(range) + 1
            }
            lines.append(LyricLine(text: text, start: time, end: time + 1.45, words: words))
        }
        score = Score(lyricsfile: lines, duration: 30, incomplete: false)
        precondition(score?.wordCoverage == 1)
    }
}

@main
final class FramesApp: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: "Frames", sessionRole: session.role)
        config.delegateClass = FramesScene.self
        return config
    }
}

final class FramesScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: scene)
        self.window = window
        window.rootViewController = FramesController()
        window.makeKeyAndVisible()
    }
}

@MainActor
private final class FramesController: UIViewController {
    private let backdrop = TideBackdrop(frame: .zero)
    private let pane = LyricsPane(session: TelegramSession())
    private let art = ArtworkStage(frame: .zero)
    private let sample = UILabel()
    private let metrics = UILabel()
    private let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    private var display: CADisplayLink?
    private var first: Double?
    private var loaded: JerkgramFonts.Catalog?
    private var family: String?
    private var ready = false
    private var phase = -1
    private var lastProbe = 0.0
    private var trace = [[String: Any]]()
    private var samples = 0

    override var prefersStatusBarHidden: Bool { true }
    override func viewDidLoad() {
        super.viewDidLoad()
        overrideUserInterfaceStyle = .dark
        view.backgroundColor = .black
        for item in [backdrop, pane, art, sample, metrics] { view.addSubview(item) }
        sample.text = "Пример № 230 · Café"
        metrics.text = "Йщёру · 0123456789"
        metrics.textColor = .secondaryLabel
        sample.textColor = .label
        sample.font = Font.jerkgram(ofSize: 17, weight: .semibold)
        metrics.font = Font.jerkgramDigits(ofSize: 15, weight: .regular)
        pane.setEntrance(1)
        pane.update(soften: true)
        backdrop.reading = 1
        applyCover(0)
        JerkgramFonts.perform(.list, generation: nil) { [weak self] result in
            guard let self, case let .success(catalog) = result else { return }
            self.loaded = catalog
            self.findFont(["Georgia", "AvenirNext-Regular", "ArialMT", "TimesNewRomanPSMT", "Verdana"])
        }
    }

    private func findFont(_ choices: [String]) {
        guard let item = choices.first else { ready = true; return }
        let remaining = Array(choices.dropFirst())
        guard let font = UIFont(name: item, size: 17),
              let url = CTFontCopyAttribute(font as CTFont, kCTFontURLAttribute) as? URL,
              url.isFileURL else { findFont(remaining); return }
        // Only installed simulator faces. No fonts leave this disposable device.
        JerkgramFonts.perform(.add([url]), generation: loaded?.generation) { [weak self] result in
            guard let self else { return }
            if case let .success(catalog) = result, let name = catalog.families.first {
                self.loaded = catalog
                self.family = name
                self.ready = true
            } else {
                self.findFont(remaining)
            }
        }
    }

    private func select(_ choice: JerkgramFontChoice) {
        JerkgramFonts.perform(.select(choice), generation: loaded?.generation) { [weak self] result in
            guard let self, case let .success(catalog) = result else { return }
            self.loaded = catalog
            self.sample.font = Font.jerkgram(ofSize: 17, weight: .semibold)
            self.metrics.font = Font.jerkgramDigits(ofSize: 15, weight: .regular)
            self.pane.refreshFont()
        }
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        let safe = view.bounds.inset(by: view.safeAreaInsets)
        let stage = TideStage(safe: safe, playing: true)
        let glow = TideGlow(stage: stage, safe: safe)
        backdrop.frame = view.bounds
        pane.glow = glow
        pane.anchorHeight = stage.page.height
        pane.frame = glow.expanded(stage.page)
        let top = stage.page.minY - 78
        art.frame = CGRect(x: stage.page.minX, y: top, width: 58, height: 58)
        let left = art.frame.maxX + 14
        sample.frame = CGRect(x: left, y: top + 5, width: stage.page.maxX - left, height: 24)
        metrics.frame = CGRect(x: left, y: top + 30, width: sample.frame.width, height: 22)
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard display == nil else { return }
        let link = CADisplayLink(target: self, selector: #selector(self.update(_:)))
        link.preferredFramesPerSecond = 60
        link.add(to: .main, forMode: .common)
        display = link
    }

    private func applyCover(_ version: Int) {
        let a = version == 0 ? UIColor.systemIndigo : .systemTeal
        let b = version == 0 ? UIColor.systemPink : .systemOrange
        let image = UIGraphicsImageRenderer(size: CGSize(width: 128, height: 128)).image { painter in
            a.setFill()
            painter.fill(CGRect(x: 0, y: 0, width: 128, height: 128))
            b.setFill()
            painter.cgContext.fillEllipse(in: CGRect(x: 26, y: 18, width: 132, height: 132))
            UIColor.systemYellow.setFill()
            painter.cgContext.fillEllipse(in: CGRect(x: 18, y: 28, width: 56, height: 56))
        }
        backdrop.select(version == 1 ? .blurredCover : .dynamic, recoveryAllowed: true)
        backdrop.change(to: image)
        art.configure(title: "230", image: image, version: version)
    }

    private func mark(_ name: String) {
        let file = directory.appendingPathComponent(name)
        try! JSONSerialization.data(withJSONObject: trace).write(to: file, options: .atomic)
    }

    @objc private func update(_ sender: CADisplayLink) {
        let now = CACurrentMediaTime()
        if first == nil && ready && pane.canExpand && now - lastProbe > 0.1 {
            lastProbe = now
            if FileManager.default.fileExists(atPath: directory.appendingPathComponent("go").path) {
                first = now
            } else if phase < 0 {
                phase = 0
                mark("ready")
            }
        }
        let t = first.map { now - $0 } ?? 0
        let next = t < 3.8 ? 0 : (t < 6.6 ? 1 : (t < 9.5 ? 2 : (t < 11.9 ? 3 : 4)))
        if phase >= 0 && next != phase {
            phase = next
            if phase == 1 {
                overrideUserInterfaceStyle = .light
                select(family.map(JerkgramFontChoice.imported) ?? .serif)
                applyCover(1)
            } else if phase == 2 {
                overrideUserInterfaceStyle = .dark
                applyCover(2)
            } else if phase == 4 {
                select(.system)
            }
        }
        let budget = TideBudget(display: 60, lyrics: true, power: phase == 2, warm: false, hot: phase == 3,
                                reduce: false, opaque: false)
        pane.quality = budget.textQuality
        let contentTime = min(t, 11.9)
        pane.render(at: contentTime, host: now, animated: true)
        backdrop.update(at: now, motion: {
            samples += 1
            return LabMotion(bass: 0.4, level: 0.6, beat: 0.3)
        }, playing: phase < 4, budget: budget)
        guard first != nil else { return }
        if t - lastProbe >= 0.12 || trace.isEmpty {
            lastProbe = t
            let font = sample.font!
            let info: [String: Any] = [
                "playing": phase < 4, "samples": samples, "lyricClock": contentTime,
                "seconds": t, "phase": phase, "dynamic": backdrop.dynamic, "visible": backdrop.fieldVisible,
                "tier": backdrop.qualityTier, "failure": backdrop.failureCode, "field": budget.fieldFPS,
                "font": font.fontName, "import": family ?? "", "fontHeight": font.lineHeight,
                "fontSize": font.pointSize, "row": NSStringFromCGRect(sample.frame),
                "label": NSStringFromCGSize(sample.intrinsicContentSize), "pane": NSStringFromCGRect(pane.frame),
                "digits": NSStringFromCGSize(metrics.intrinsicContentSize), "scale": traitCollection.displayScale,
                "ready": pane.canExpand, "idle": !pane.settling
            ]
            trace.append(info)
        }
        if t >= 14 {
            sender.invalidate()
            display = nil
            mark("done.json")
        }
    }
}
