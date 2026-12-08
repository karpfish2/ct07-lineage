// Boot animation for CT07 (240x320, LineageOS 14.1): a 3x3 keypad whose keys light up one by one,
// then a light runs around the ring while the system boots, and the wordmark "CT07 Key".
//
//   swift make-bootanim.swift <out-dir> [--accent RRGGBB]
//   swift make-bootanim.swift --splash <out.png> [--accent RRGGBB]
//
// Writes <out-dir>/desc.txt and <out-dir>/part{0,1,2}/NNNNN.png; pack them with pack-bootanim.py.
// --splash renders one still frame in the same style for the LK logo (see ../splash/).
import AppKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let W = 240, H = 320, FPS = 30
let INTRO = 48, LOOP = 48, OUTRO = 15

// MARK: colours (accent defaults to the "Amber" Key apps seed, dark-theme tone ~80)
struct RGB { var r, g, b: Double }
func hex(_ s: String) -> RGB {
    let v = Int(s, radix: 16) ?? 0xF9BC4B
    return RGB(r: Double((v >> 16) & 255) / 255, g: Double((v >> 8) & 255) / 255, b: Double(v & 255) / 255)
}
func mix(_ a: RGB, _ b: RGB, _ t: Double) -> RGB {
    RGB(r: a.r + (b.r - a.r) * t, g: a.g + (b.g - a.g) * t, b: a.b + (b.b - a.b) * t)
}
func cg(_ c: RGB, _ alpha: Double = 1) -> CGColor {
    CGColor(srgbRed: c.r, green: c.g, blue: c.b, alpha: alpha)
}

var args = Array(CommandLine.arguments.dropFirst())
var accentHex = "F9BC4B"
if let i = args.firstIndex(of: "--accent"), i + 1 < args.count {
    accentHex = args[i + 1]
    args.removeSubrange(i...(i + 1))
}
var splashPath: String? = nil
if let i = args.firstIndex(of: "--splash"), i + 1 < args.count {
    splashPath = args[i + 1]
    args.removeSubrange(i...(i + 1))
}
guard args.count == (splashPath == nil ? 1 : 0) else {
    FileHandle.standardError.write("usage: swift make-bootanim.swift <out-dir> | --splash <out.png> [--accent RRGGBB]\n".data(using: .utf8)!)
    exit(2)
}
let outDir = URL(fileURLWithPath: args.first ?? "/tmp")

let accent = hex(accentHex)
let onAccent = mix(accent, RGB(r: 0.1, g: 0.07, b: 0), 0.82)      // dark digit on a lit key
let keyIdle = RGB(r: 0.105, g: 0.10, b: 0.095)
let keyEdge = RGB(r: 0.23, g: 0.215, b: 0.20)
let digitIdle = RGB(r: 0.55, g: 0.53, b: 0.49)
let white = RGB(r: 0.96, g: 0.95, b: 0.93)

// MARK: layout (top-left coordinates, converted when drawing)
let keyW = 60.0, keyH = 44.0, gapX = 12.0, gapY = 10.0, radius = 11.0
let gridW = keyW * 3 + gapX * 2, gridH = keyH * 3 + gapY * 2
let wordGap = 28.0, wordSize = 27.0
let blockH = gridH + wordGap + wordSize
let gridX = (Double(W) - gridW) / 2
let gridY = ((Double(H) - blockH) / 2).rounded()
let wordBaseline = gridY + gridH + wordGap + wordSize * 0.78

func roundedFont(_ size: Double, _ weight: NSFont.Weight) -> NSFont {
    let base = NSFont.systemFont(ofSize: size, weight: weight)
    if let d = base.fontDescriptor.withDesign(.rounded), let f = NSFont(descriptor: d, size: size) { return f }
    return base
}
let digitFont = roundedFont(21, .semibold)
let wordFont = roundedFont(wordSize, .bold)
let footerFont = roundedFont(11, .medium)
let footerColor = RGB(r: 0.42, g: 0.40, b: 0.37)

// MARK: key state per frame
struct Key { var appear = 1.0; var lit = 0.0 }
struct Frame { var keys = [Key](repeating: Key(), count: 9); var word = 1.0; var fade = 1.0; var footer = false }

func clamp(_ x: Double) -> Double { min(1, max(0, x)) }
func easeOut(_ t: Double) -> Double { 1 - pow(1 - clamp(t), 3) }
func easeOutBack(_ t: Double) -> Double {
    let t = clamp(t), c1 = 1.5, c3 = c1 + 1
    return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)
}

let ring = [0, 1, 2, 5, 8, 7, 6, 3]   // 1-2-3-6-9-8-7-4

func loopLit(_ f: Int) -> [Double] {
    var lit = [Double](repeating: 0, count: 9)
    let head = Double(f) / Double(LOOP) * Double(ring.count)
    for (k, idx) in ring.enumerated() {
        var d = (head - Double(k)).truncatingRemainder(dividingBy: Double(ring.count))
        if d < 0 { d += Double(ring.count) }
        // d = how far the head has gone past this key; rising edge just before the head arrives
        let tail = pow(clamp(1 - d / 3.2), 1.6)
        let rise = clamp((d - Double(ring.count) + 0.6) / 0.6)
        lit[idx] = max(tail, rise)
    }
    lit[4] = 0.12 + 0.2 * (0.5 - 0.5 * cos(2 * Double.pi * Double(f) / Double(LOOP / 2)))
    return lit
}

func introFrame(_ f: Int) -> Frame {
    var fr = Frame()
    let loop0 = loopLit(0)
    let blend = clamp(Double(f - 36) / 11)          // ease into the loop's first frame
    for i in 0..<9 {
        let start = 2 + i * 3
        let t = Double(f - start)
        fr.keys[i].appear = t < 0 ? 0 : easeOutBack(t / 9)
        let flash = t < 0 ? 0 : pow(clamp(1 - t / 15), 1.4)
        fr.keys[i].lit = max(flash, loop0[i] * blend)
    }
    fr.word = easeOut(Double(f - 28) / 14)
    return fr
}

func loopFrame(_ f: Int) -> Frame {
    var fr = Frame()
    let lit = loopLit(f)
    for i in 0..<9 { fr.keys[i].lit = lit[i] }
    return fr
}

func outroFrame(_ f: Int) -> Frame {
    var fr = Frame()
    let up = easeOut(Double(f + 1) / 5)
    for i in 0..<9 { fr.keys[i].lit = 0.35 + 0.65 * up }
    fr.fade = 1 - easeOut(Double(f - 4) / 10)
    return fr
}

// MARK: drawing
// Digit stays light on a dim key and turns dark once the fill is bright, so it never blends in.
func digitColor(_ fill: RGB, _ lit: Double) -> RGB {
    let lum = 0.2126 * fill.r + 0.7152 * fill.g + 0.0722 * fill.b
    let t = clamp((lum - 0.33) / 0.03)   // a narrow switch: a slow cross-fade passes through the fill colour
    let light = mix(digitIdle, white, clamp(lit * 2))
    return mix(light, onAccent, t * t * (3 - 2 * t))
}

func attr(_ s: String, _ font: NSFont, _ color: RGB, _ alpha: Double) -> NSAttributedString {
    NSAttributedString(string: s, attributes: [
        .font: font,
        NSAttributedString.Key(kCTForegroundColorAttributeName as String): cg(color, alpha),
    ])
}

func drawText(_ s: String, font: NSFont, size: Double, color: RGB, alpha: Double,
              cx: Double, baseline: Double?, centerY: Double) {
    guard let ctx = currentCtx else { return }
    let f = size == font.pointSize ? font : (NSFont(descriptor: font.fontDescriptor, size: size) ?? font)
    let line = CTLineCreateWithAttributedString(attr(s, f, color, alpha))
    let b = CTLineGetBoundsWithOptions(line, .useGlyphPathBounds)
    let x = cx - b.width / 2 - b.minX
    let y = Double(H) - centerY - b.height / 2 - b.minY
    ctx.textPosition = CGPoint(x: x, y: y)
    CTLineDraw(line, ctx)
}

func drawWord(alpha: Double, baseline: Double) {
    guard let ctx = currentCtx else { return }
    let s = NSMutableAttributedString(attributedString: attr("CT07 ", wordFont, white, alpha))
    s.append(attr("Key", wordFont, accent, alpha))
    let line = CTLineCreateWithAttributedString(s)
    let w = CTLineGetTypographicBounds(line, nil, nil, nil)
    ctx.textPosition = CGPoint(x: (Double(W) - w) / 2, y: Double(H) - baseline)
    CTLineDraw(line, ctx)
}

// drawText/drawWord need the context being drawn into
var currentCtx: CGContext?

func render(_ fr: Frame) -> CGImage {
    let ctx = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
    currentCtx = ctx
    let img = drawInto(ctx, fr)
    currentCtx = nil
    return img
}

func drawInto(_ ctx: CGContext, _ fr: Frame) -> CGImage {
    // same as draw(), but on the given context so the text helpers can reach it
    ctx.setShouldAntialias(true)
    ctx.setAllowsFontSmoothing(false)
    ctx.setFillColor(cg(RGB(r: 0, g: 0, b: 0)))
    ctx.fill(CGRect(x: 0, y: 0, width: W, height: H))
    let fade = fr.fade
    for i in 0..<9 {
        let k = fr.keys[i]
        if k.appear <= 0.001 { continue }
        let col = Double(i % 3), row = Double(i / 3)
        let cx = gridX + col * (keyW + gapX) + keyW / 2
        let cy = gridY + row * (keyH + gapY) + keyH / 2
        let s = 0.6 + 0.4 * k.appear
        let alpha = clamp(k.appear) * fade
        let w = keyW * s, h = keyH * s
        let rect = CGRect(x: cx - w / 2, y: Double(H) - cy - h / 2, width: w, height: h)
        let path = CGPath(roundedRect: rect, cornerWidth: radius * s, cornerHeight: radius * s, transform: nil)
        let lit = clamp(k.lit)
        if lit > 0.05 {
            ctx.saveGState()
            ctx.setShadow(offset: .zero, blur: 12 * lit, color: cg(accent, 0.6 * lit * alpha))
            ctx.setFillColor(cg(mix(keyIdle, accent, lit), alpha))
            ctx.addPath(path); ctx.fillPath()
            ctx.restoreGState()
        }
        ctx.setFillColor(cg(mix(keyIdle, accent, lit), alpha))
        ctx.addPath(path); ctx.fillPath()
        ctx.setStrokeColor(cg(mix(keyEdge, accent, lit), alpha))
        ctx.setLineWidth(1)
        ctx.addPath(CGPath(roundedRect: rect.insetBy(dx: 0.5, dy: 0.5), cornerWidth: radius * s - 0.5,
                           cornerHeight: radius * s - 0.5, transform: nil))
        ctx.strokePath()
        drawText("\(i + 1)", font: digitFont, size: 21 * s, color: digitColor(mix(keyIdle, accent, lit), lit), alpha: alpha,
                 cx: cx, baseline: nil, centerY: cy)
    }
    if fr.word > 0.001 {
        drawWord(alpha: clamp(fr.word) * fade, baseline: wordBaseline + (1 - fr.word) * 8)
    }
    if fr.footer {
        drawText("LineageOS 14.1", font: footerFont, size: 11, color: footerColor, alpha: 1,
                 cx: Double(W) / 2, baseline: nil, centerY: Double(H) - 16)
    }
    return ctx.makeImage()!
}

func writePNG(_ img: CGImage, _ url: URL) {
    let dst = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dst, img, nil)
    if !CGImageDestinationFinalize(dst) { fatalError("cannot write \(url.path)") }
}

if let path = splashPath {
    var fr = Frame()
    fr.keys[4].lit = 1        // key 5 glows, the rest idle
    fr.footer = true
    writePNG(render(fr), URL(fileURLWithPath: path))
    print("splash ->", path)
    exit(0)
}

let fm = FileManager.default
try? fm.removeItem(at: outDir)
let parts: [(String, Int, (Int) -> Frame)] = [("part0", INTRO, introFrame), ("part1", LOOP, loopFrame), ("part2", OUTRO, outroFrame)]
for (name, count, fn) in parts {
    let dir = outDir.appendingPathComponent(name)
    try fm.createDirectory(at: dir, withIntermediateDirectories: true)
    for f in 0..<count {
        writePNG(render(fn(f)), dir.appendingPathComponent(String(format: "%05d.png", f)))
    }
}
// c = play to the end even when boot has finished; p 0 = loop until boot completes
let desc = "\(W) \(H) \(FPS)\nc 1 0 part0\np 0 0 part1\nc 1 0 part2\n"
try desc.write(to: outDir.appendingPathComponent("desc.txt"), atomically: true, encoding: .utf8)
print("frames:", INTRO + LOOP + OUTRO, "->", outDir.path)
