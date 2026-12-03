// Prints the text of a document: `Voi --document FILE`.
//
// Python runs this in the locked room, with a copy of one file and no network. A broken or
// evil file can at worst end this short program.
//
// Pictures and scans are not read here. Apple's text recognition wants the driver of the
// neural chip, and that door stays shut for files from anywhere. Claude can look at them.

import AppKit
import PDFKit

func printDocument(_ path: String) -> Never {
    let url = URL(fileURLWithPath: path)
    let text: String?
    if url.pathExtension.lowercased() == "pdf" {
        text = pdfText(url)
    } else {
        text = (try? NSAttributedString(url: url, options: [:], documentAttributes: nil))?.string
    }
    guard let text else { fail("unreadable") }
    FileHandle.standardOutput.write(Data(text.utf8))
    exit(0)
}

private func pdfText(_ url: URL) -> String? {
    guard let document = PDFDocument(url: url), !document.isLocked else { return nil }
    let pages = (0..<min(document.pageCount, 2000)).map { document.page(at: $0)?.string ?? "" }
    if pages.allSatisfy({ $0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }) { return "" }
    return pages.enumerated().map { "=== Page \($0 + 1) ===\n\($1)" }.joined(separator: "\n")
}
