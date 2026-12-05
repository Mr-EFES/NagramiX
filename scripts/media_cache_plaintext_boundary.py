"""Bound the real 13.5 plaintext IO API; this does not implement cache crypto."""
from pathlib import Path

BOUNDARY = r'''
// IO adapter: ciphertext and expected plaintext deliberately differ. Native
// encryption/key management executes only in the full Postbox/SDK build.
enum MediaBoxContent {
 static var plaintext:[String:Data]=[:]
 static var failures:Set<String>=[]
 static func contentSize(path:String)->Int64? {
  if failures.contains(path){return nil}
  if let bytes=plaintext[path]{return Int64(bytes.count)}
  return (try? FileManager.default.attributesOfItem(atPath:path)[.size] as? NSNumber)?.int64Value
 }
 static func export(path:String,to destinationPath:String)->Bool {
  if failures.contains(path){return false}
  do {let bytes=try plaintext[path] ?? Data(contentsOf:URL(fileURLWithPath:path));try bytes.write(to:URL(fileURLWithPath:destinationPath));return true}
  catch{return false}
 }
}
extension MediaBox {
 func completedResourceStoragePath(_ resource:MediaResource)->String? {completedResourcePath(resource)}
}
'''


def verify_api(source):
    text=(Path(source)/'submodules/Postbox/Sources/MediaBoxContent.swift').read_text()
    for value in ('public enum MediaBoxContent', 'public static func contentSize(path: String) -> Int64?',
                  'public static func export(path: String, to destinationPath: String) -> Bool',
                  'public extension MediaResourceData', 'func export(to destinationPath: String) -> Bool',
                  'return MediaBoxContent.export(path: self.storagePath, to: destinationPath)'):
        assert value in text,value
    box=(Path(source)/'submodules/Postbox/Sources/MediaBox.swift').read_text()
    assert 'public func completedResourceStoragePath(_ resource: MediaResource, pathExtension: String? = nil) -> String?' in box


def adapt_boundary(code,source):
    """Leave historical 13.2 fixtures and their defaults unchanged."""
    if not (Path(source)/'submodules/Postbox/Sources/MediaBoxContent.swift').is_file():
        return code
    verify_api(source)
    assert 'enum MediaBoxContent {' not in code
    return code+'\n'+BOUNDARY
