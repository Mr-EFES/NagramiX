"""Large browser exception imports, off-main work and atomic option writes."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    root = Path(source) / 'submodules/BrowserUI/Sources'
    home = (root / 'NagramiXBrowserHome.swift').read_text()
    service = (root / 'NagramiXBrowserProtection.swift').read_text()
    picker = block(home, 'public func documentPicker(')
    assert picker.index('DispatchQueue.global') < picker.index('nxImportedExceptions(input)') < picker.rindex('DispatchQueue.main.async')
    assert 'bytes.count <= maxBytes' in picker and 'self.service.update(change: { $0.exceptions.formUnion(hosts) })' in picker
    export = block(home, 'private func export(')
    assert export.index('DispatchQueue.global') < export.index('hosts.sorted()') < export.index('try text.write') < export.index('DispatchQueue.main.async')
    table = block(home, 'private final class NXExceptionRows:')
    assert 'dequeueReusableCell' in table and 'cellForRowAt' in table
    assert 'domains.count + 2' in table and 'for host in' not in block(home, 'private func exceptions()')
    display = block(table, 'func display(')
    assert display.index('DispatchQueue.global') < display.index('hosts.sorted()') < display.index('DispatchQueue.main.async')
    assert display.index('self.revision == version') < display.index('self.domains = sorted')
    options = block(service, 'func setOptions(')
    # Skip the default change closure in update's parameter list.
    update = block(service.replace(' = { _ in })', ')'), 'func update(refresh:')
    for operation in (options, update):
        assert 'ruleQueue.async { [weak self, folder] in' in operation
    assert options.index('ruleQueue.async') < options.index('JSONEncoder()') < options.index('DispatchQueue.main.async')
    assert 'options: .atomic' in options
    fixture = Path(__file__).with_name('tests') / 'NagramiXBrowserRules.swift'
    code = '\n'.join([
        (root / 'NagramiXBrowserRules.swift').read_text(),
        block((root / 'NagramiXBrowserLibrary.swift').read_text(), 'struct NXBrowserLink:'),
        block(home, 'private func nxImportedExceptions('),
        'private let ruleQueue = DispatchQueue(label: "test.browser.io")',
        service[service.index('private func removeCompiled'):service.index('extension NagramiXBrowserProtection {')],
        fixture.read_text().split('extension NagramiXBrowserProtection {', 1)[0],
        r"""
extension NagramiXBrowserProtection {
    fileprivate static func exercise(_ input: String, hosts: [String]) throws {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let file = folder.appendingPathComponent("settings.json")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        var original = NXBrowserPreferences()
        original.automatic = false
        original.compiledFormat = NXRuleSet.format
        original.exceptions = ["keep.example.org"]
        try JSONEncoder().encode(original).write(to: file)
        let service = NagramiXBrowserProtection(folder: folder)
        service.prepare()
        precondition(!service.busy)
        service.update(completion: { ok in
            dispatchPrecondition(condition: .onQueue(.main))
            precondition(ok && !service.busy && service.exceptionRevision == 1)
            precondition(service.settings.exceptions.count == 20_001 && service.settings.exceptions.contains("keep.example.org"))
            let entries = service.settings.exceptions.sorted().joined(separator: "\n")
            precondition(entries == input + "\nkeep.example.org")
            precondition(expectedRequests.isEmpty)
            ruleQueue.suspend()
            service.setOptions { $0.enabled = false }
            precondition(service.busy && service.settings.enabled)
            service.setOptions { _ in fatalError("Two simultaneous option writes") }
            ruleQueue.resume()
            ruleQueue.async {
                let saved = try! JSONDecoder().decode(NXBrowserPreferences.self, from: Data(contentsOf: file))
                DispatchQueue.main.async {
                    precondition(!service.busy && !service.settings.enabled && !saved.enabled)
                    precondition(saved.exceptions == service.settings.exceptions)
                    try! FileManager.default.removeItem(at: folder)
                    // A plain file in place of the directory forces persistence to fail.
                    try! Data().write(to: folder)
                    service.setOptions { $0.enabled = true }
                    ruleQueue.async {
                        DispatchQueue.main.async {
                            precondition(service.failed && !service.busy && !service.settings.enabled)
                            precondition(service.exceptionRevision == 1)
                            try! FileManager.default.removeItem(at: folder)
                            print("20,000 domains, rejected invalid batch, deduplication, off-main mutation, serialized options and failed-write rollback passed")
                            exit(0)
                        }
                    }
                }
            }
        }, change: {
            dispatchPrecondition(condition: .onQueue(ruleQueue))
            $0.exceptions.formUnion(hosts)
        })
    }
}

@main private struct BrowserPerformance {
    static func main() {
        ruleQueue.async {
            let input = (0..<20_000).map { "d" + String(100_000 + $0) + ".example.org" }.joined(separator: "\n")
            precondition(input.utf8.count < 512 * 1024)
            precondition(nxImportedExceptions("") == nil)
            precondition(nxImportedExceptions(input + "\ninvalid address") == nil)
            let hosts = nxImportedExceptions(input + "\r\nHTTPS://D100000.EXAMPLE.ORG/path\n")!
            precondition(hosts.count == 20_001 && hosts.first == hosts.last)
            DispatchQueue.main.async {
                try! NagramiXBrowserProtection.exercise(input, hosts: hosts)
            }
        }
        dispatchMain()
    }
}
"""])
    with tempfile.TemporaryDirectory() as name:
        for result in execute(swiftc, Path(name), 'BrowserPerformance', code):
            print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
