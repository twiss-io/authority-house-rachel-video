import Foundation
import Vision
import AppKit
let dir = CommandLine.arguments[1]
let fm = FileManager.default
let files = try fm.contentsOfDirectory(atPath: dir).filter{$0.hasSuffix(".jpg")}.sorted()
for f in files {
  guard let img = NSImage(contentsOfFile: dir + "/" + f), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let req = VNRecognizeTextRequest()
  req.recognitionLevel = .accurate
  req.recognitionLanguages = ["zh-Hans","en-US"]
  req.usesLanguageCorrection = true
  let h = VNImageRequestHandler(cgImage: cg, options: [:])
  try? h.perform([req])
  var lines: [[String: Any]] = []
  for o in (req.results ?? []) {
    if let c = o.topCandidates(1).first { lines.append(["t": c.string, "y": Double(o.boundingBox.midY), "c": Double(c.confidence)]) }
  }
  let obj: [String: Any] = ["f": f, "lines": lines]
  let d = try JSONSerialization.data(withJSONObject: obj, options: [])
  print(String(data: d, encoding: .utf8)!)
}
