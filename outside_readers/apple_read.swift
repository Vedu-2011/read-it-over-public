// macOS's own PDF code reads each PDF: PDFKit (page text, title, outline, page labels, links, form fields) and
// CoreGraphics (the tag tree with Alt text and marked-content ids, read with CGPDF* calls). It also draws every page
// at 150 dpi with CoreGraphics and compares the original and fixed pictures pixel by pixel.
// Nothing of ours reads the file. Build: swiftc -O -o apple_read apple_read.swift
// usage: apple_read out.json orig1.pdf fixed1.pdf [orig2.pdf fixed2.pdf ...]
import CoreGraphics
import Foundation
import ImageIO
import PDFKit
import UniformTypeIdentifiers

let DPI: CGFloat = 150
let MAX_DEPTH = 200

func str(_ s: CGPDFStringRef?) -> String? { s.flatMap { CGPDFStringCopyTextString($0) as String? } }

func name(_ d: CGPDFDictionaryRef, _ key: String) -> String? {
    var p: UnsafePointer<CChar>? = nil
    return CGPDFDictionaryGetName(d, key, &p) ? p.map { String(cString: $0) } : nil
}

func string(_ d: CGPDFDictionaryRef, _ key: String) -> String? {
    var s: CGPDFStringRef? = nil
    return CGPDFDictionaryGetString(d, key, &s) ? str(s) : nil
}

/// Walks the tag tree in kid order. Returns units per page index: ["mc": n] or ["alt": s, "role": r, "mcids": [..]].
func structSeq(_ doc: CGPDFDocument) -> [Int: [[String: Any]]] {
    var pageIndex: [CGPDFDictionaryRef: Int] = [:]
    for i in 0..<doc.numberOfPages {
        if let p = doc.page(at: i + 1), let d = p.dictionary { pageIndex[d] = i }
    }
    var out: [Int: [[String: Any]]] = [:]
    guard let cat = doc.catalog else { return out }
    var root: CGPDFDictionaryRef? = nil
    guard CGPDFDictionaryGetDictionary(cat, "StructTreeRoot", &root), let r = root else { return out }

    func pageOf(_ d: CGPDFDictionaryRef, _ inherited: Int?) -> Int? {
        var pg: CGPDFDictionaryRef? = nil
        if CGPDFDictionaryGetDictionary(d, "Pg", &pg), let p = pg { return pageIndex[p] ?? inherited }
        return inherited
    }

    // Visits the kids of a K entry; calls back with (mcid, page) or (element dict, page).
    func kids(_ d: CGPDFDictionaryRef, _ pg: Int?, _ mc: (Int, Int?) -> Void, _ el: (CGPDFDictionaryRef, Int?) -> Void) {
        var obj: CGPDFObjectRef? = nil
        guard CGPDFDictionaryGetObject(d, "K", &obj), let k = obj else { return }
        func one(_ o: CGPDFObjectRef) {
            var n: CGPDFInteger = 0
            var sub: CGPDFDictionaryRef? = nil
            if CGPDFObjectGetValue(o, .integer, &n) { mc(Int(n), pg); return }
            if CGPDFObjectGetValue(o, .dictionary, &sub), let s = sub {
                let t = name(s, "Type")
                if t == "MCR" {
                    var m: CGPDFInteger = 0
                    if CGPDFDictionaryGetInteger(s, "MCID", &m) { mc(Int(m), pageOf(s, pg)) }
                } else if t == "OBJR" {
                    return
                } else { el(s, pg) }
            }
        }
        var arr: CGPDFArrayRef? = nil
        if CGPDFObjectGetValue(k, .array, &arr), let a = arr {
            for i in 0..<CGPDFArrayGetCount(a) {
                var o: CGPDFObjectRef? = nil
                if CGPDFArrayGetObject(a, i, &o), let oo = o { one(oo) }
            }
        } else { one(k) }
    }

    func mcidsUnder(_ d: CGPDFDictionaryRef, _ pg: Int?, _ depth: Int, _ acc: inout [(Int, Int?)]) {
        if depth > MAX_DEPTH { return }
        // Marks and child elements in kid order, so a Formula holding a child Span keeps its marks in order.
        var order: [(Int?, Int?, CGPDFDictionaryRef?)] = []
        kids(d, pg, { m, p in order.append((m, p, nil)) }, { s, p in order.append((nil, p, s)) })
        for (m, p, s) in order {
            if let m = m { acc.append((m, p)) }
            if let s = s { mcidsUnder(s, pageOf(s, p), depth + 1, &acc) }
        }
    }

    func walk(_ d: CGPDFDictionaryRef, _ inherited: Int?, _ depth: Int) {
        if depth > MAX_DEPTH { return }
        let pg = pageOf(d, inherited)
        if let alt = string(d, "Alt"), !alt.isEmpty {
            var acc: [(Int, Int?)] = []
            mcidsUnder(d, pg, depth, &acc)
            let pages = Set(acc.compactMap { $0.1 })
            for p in (pages.isEmpty ? Set(pg.map { [$0] } ?? []) : pages) {
                out[p, default: []].append(["alt": alt, "role": name(d, "S") ?? "",
                                            "mcids": acc.filter { $0.1 == p }.map { $0.0 }])
            }
            return
        }
        // Kids in their own order: marks and child elements interleaved.
        var obj: CGPDFObjectRef? = nil
        guard CGPDFDictionaryGetObject(d, "K", &obj), obj != nil else { return }
        var order: [(Int?, Int?, CGPDFDictionaryRef?)] = []
        kids(d, pg, { m, p in order.append((m, p, nil)) }, { s, p in order.append((nil, p, s)) })
        for (m, p, s) in order {
            if let m = m, let p = p { out[p, default: []].append(["mc": m]) }
            if let s = s { walk(s, p, depth + 1) }
        }
    }
    walk(r, nil, 0)
    return out
}

func savePNG(_ px: [UInt8], _ w: Int, _ path: String) {
    let h = px.count / (w * 4)
    guard let provider = CGDataProvider(data: Data(px) as CFData),
          let img = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!,
                            bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue),
                            provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent),
          let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL,
                                                     UTType.png.identifier as CFString, 1, nil) else { return }
    CGImageDestinationAddImage(dest, img, nil)
    CGImageDestinationFinalize(dest)
}

func width(_ page: CGPDFPage) -> Int { Int((page.getBoxRect(.cropBox).width * DPI / 72).rounded()) }

func render(_ page: CGPDFPage) -> [UInt8]? {
    let box = page.getBoxRect(.cropBox)
    let w = Int((box.width * DPI / 72).rounded()), h = Int((box.height * DPI / 72).rounded())
    guard w > 0, h > 0, let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                                            space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.scaleBy(x: DPI / 72, y: DPI / 72)
    ctx.translateBy(x: -box.minX, y: -box.minY)
    ctx.drawPDFPage(page)
    guard let data = ctx.data else { return nil }
    return Array(UnsafeBufferPointer(start: data.assumingMemoryBound(to: UInt8.self), count: w * h * 4))
}

func describe(_ url: URL) -> [String: Any] {
    guard let doc = PDFDocument(url: url) else { return ["opened": false] }
    var pages: [[String: Any]] = []
    for i in 0..<doc.pageCount {
        guard let p = doc.page(at: i) else { continue }
        var links: [String] = [], fields: [String] = []
        for a in p.annotations {
            if a.type == "Link" { links.append(a.url?.absoluteString ?? (a.destination != nil ? "dest" : "other")) }
            if a.type == "Widget" { fields.append(a.fieldName ?? "") }
        }
        pages.append(["page": i + 1, "stream": [p.string ?? ""], "label": p.label ?? "", "links": links, "fields": fields])
    }
    var outline: [String] = []
    func walkOutline(_ o: PDFOutline?, _ depth: Int) {
        guard let o = o, depth < 50 else { return }
        for i in 0..<o.numberOfChildren { if let c = o.child(at: i) { outline.append(c.label ?? ""); walkOutline(c, depth + 1) } }
    }
    walkOutline(doc.outlineRoot, 0)
    let attrs = doc.documentAttributes ?? [:]
    var lang: String? = nil
    if let cg = doc.documentRef, let cat = cg.catalog { lang = string(cat, "Lang") }
    var seqs: [String: Any] = [:]
    if let cg = doc.documentRef { for (k, v) in structSeq(cg) { seqs[String(k + 1)] = v } }
    return ["opened": true, "pages": pages, "outline": outline, "lang": lang as Any,
            "title": (attrs[PDFDocumentAttribute.titleAttribute] as? String) as Any,
            "labels": pages.map { $0["label"] ?? "" }, "seq": seqs, "locked": doc.isLocked]
}

let args = Array(CommandLine.arguments.dropFirst())
let outPath = args[0]
var files: [String: Any] = [:]
var pictures: [String: Any] = [:]
var i = 1
while i + 1 < args.count {
    let a = URL(fileURLWithPath: args[i]), b = URL(fileURLWithPath: args[i + 1])
    files[a.lastPathComponent] = describe(a)
    files[b.lastPathComponent] = describe(b)
    var diff: [[String: Int]] = []
    var checked = 0
    if let da = CGPDFDocument(a as CFURL), let db = CGPDFDocument(b as CFURL), da.numberOfPages == db.numberOfPages {
        for n in 1...max(da.numberOfPages, 1) where da.numberOfPages > 0 {
            autoreleasepool {
                guard let pa = da.page(at: n), let pb = db.page(at: n) else { return }
                let ra = render(pa), rb = render(pb)
                checked += 1
                if ra == nil || rb == nil || ra!.count != rb!.count { diff.append(["page": n, "pixels": -1]); return }
                var d = 0
                var k = 0
                while k < ra!.count { if ra![k] != rb![k] || ra![k+1] != rb![k+1] || ra![k+2] != rb![k+2] { d += 1 }; k += 4 }
                if d > 0 {
                    diff.append(["page": n, "pixels": d])
                    let dir = URL(fileURLWithPath: outPath).deletingLastPathComponent()
                        .appendingPathComponent("pixel-diffs/apple").path
                    try? FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
                    let stem = "\(dir)/\(a.lastPathComponent.components(separatedBy: ".")[0])-p\(n)"
                    var mask = ra!
                    var j = 0
                    while j < mask.count {
                        let same = ra![j] == rb![j] && ra![j+1] == rb![j+1] && ra![j+2] == rb![j+2]
                        mask[j] = same ? 255 : 0; mask[j+1] = same ? 255 : 0; mask[j+2] = same ? 255 : 0; mask[j+3] = 255
                        j += 4
                    }
                    savePNG(ra!, width(pa), "\(stem)-before.png")
                    savePNG(rb!, width(pb), "\(stem)-after.png")
                    savePNG(mask, width(pa), "\(stem)-diff.png")
                }
            }
        }
        pictures[a.lastPathComponent] = ["pages_checked": checked, "pages_different": diff]
    } else {
        pictures[a.lastPathComponent] = ["error": "could not open both files or page counts differ"]
    }
    i += 2
}
let v = ProcessInfo.processInfo.operatingSystemVersionString
let result: [String: Any] = ["reader": "macOS PDFKit + CoreGraphics (\(v))", "files": files, "pictures": pictures,
                             "dpi": Int(DPI)]
// PDFKit can hand back text with a lone UTF-16 half; JSON cannot hold that, so swap it for U+FFFD before saving.
func scrub(_ v: Any) -> Any {
    if let s = v as? String { return String(decoding: Array(s.utf16), as: UTF16.self) }
    if let d = v as? [String: Any] { return d.mapValues(scrub) }
    if let a = v as? [Any] { return a.map(scrub) }
    return v
}
do {
    let data = try JSONSerialization.data(withJSONObject: scrub(result), options: [])
    try data.write(to: URL(fileURLWithPath: outPath))
} catch {
    FileHandle.standardError.write("could not save \(outPath): \(error)\n".data(using: .utf8)!)
    exit(1)
}
print("macOS PDFKit + CoreGraphics: \(files.count) files -> \(outPath)")
