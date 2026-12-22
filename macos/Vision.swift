import Foundation
import Vision

// Read pixels through a pipe so scanned pages never need a temporary image file.
let image = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hans", "en-US"]
request.usesLanguageCorrection = true
try VNImageRequestHandler(data: image).perform([request])
var result = [[Any]]()
for observation in request.results ?? [] {
    guard let line = observation.topCandidates(1).first else { continue }
    let r = observation.boundingBox
    result.append([line.string, r.minX, 1-r.maxY, r.maxX, 1-r.minY])
}
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: result))
