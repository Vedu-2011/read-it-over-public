// Dev only (fh1 job 180): what Apple's PDFKit, the framework Preview shows PDFs with, puts in its accessibility tree for a PDF.
// That tree is the layer a screen reader reads from. This is NOT a screen reader test, and Preview itself is never opened:
// the PDFView below has no window, nothing is drawn on the desktop, no permission is asked for and nothing makes a sound.
//
//   swiftc -o /tmp/ax_tree engine/dev/ax_tree.swift && /tmp/ax_tree file.pdf > file.pdfkit.txt
//
// One line per node, indented. `label`, `title`, `value`, `help` ... are what the node hands over. `kept_inside` is a private
// PDFKit field (altText): the words PDFKit read from the file. When it is there and `label` is not, the words are not handed over.
import PDFKit

let handedOver = ["Role", "Label", "Title", "Value", "Help", "ValueDescription", "PlaceholderValue", "Identifier", "CustomContent", "UserInputLabels"]

func get(_ o: NSObject, _ name: String) -> String? {
    let s = NSSelectorFromString(name)
    guard o.responds(to: s), let x = o.perform(s)?.takeUnretainedValue() else { return nil }
    let t = "\(x)"
    return t.isEmpty || t == "(\n)" ? nil : t.replacingOccurrences(of: "\n", with: "\\n").replacingOccurrences(of: "\"", with: "'")
}

func dump(_ o: NSObject, _ depth: Int) {
    var parts = handedOver.compactMap { k in get(o, "accessibility" + k).map { k == "Role" ? $0 : "\(k.lowercased())=\"\($0)\"" } }
    if let alt = get(o, "altText") { parts.append("kept_inside=\"\(alt)\"") }
    print(String(repeating: " ", count: depth) + parts.joined(separator: " "))
    let kids = o.perform(NSSelectorFromString("accessibilityChildren"))?.takeUnretainedValue() as? [NSObject]
    for k in kids ?? [] { dump(k, depth + 1) }
}

guard CommandLine.arguments.count == 2, let doc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])) else {
    FileHandle.standardError.write("usage: ax_tree file.pdf (a PDF that opens)\n".data(using: .utf8)!); exit(2)
}
let view = PDFView(frame: NSRect(x: 0, y: 0, width: 800, height: 1000))
view.document = doc
RunLoop.current.run(until: Date(timeIntervalSinceNow: 1))
dump(view, 0)
