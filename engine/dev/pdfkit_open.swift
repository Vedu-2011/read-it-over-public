import PDFKit
for path in CommandLine.arguments.dropFirst() {
    guard let doc = PDFDocument(url: URL(fileURLWithPath: path)) else { print("{\"file\":\"\(path)\",\"opened\":false}"); continue }
    let text = doc.page(at: 8)?.string ?? ""
    let has = text.contains("Which fraction is equivalent to")
    print("{\"file\":\"\((path as NSString).lastPathComponent)\",\"opened\":true,\"pages\":\(doc.pageCount),\"page9_chars\":\(text.count),\"page9_has_question\":\(has)}")
}
