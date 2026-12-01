import Foundation
import Vision
import AppKit
let dir = CommandLine.arguments[1]
let files = try FileManager.default.contentsOfDirectory(atPath: dir).filter{$0.hasSuffix(".jpg")}.sorted()
for f in files {
  guard let img = NSImage(contentsOfFile: dir + "/" + f), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let req = VNDetectFaceRectanglesRequest()
  try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
  let faces = (req.results ?? []).map { o -> [Double] in
    let b = o.boundingBox
    return [Double(b.midX), 1.0 - Double(b.midY), Double(b.width), Double(b.height)]
  }
  let d = try JSONSerialization.data(withJSONObject: ["f": f, "faces": faces], options: [])
  print(String(data: d, encoding: .utf8)!)
}
