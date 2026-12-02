import Foundation

private func getAppBundle() -> Bundle {
    return .main
}

private enum SSZipArchive {
    static func createZipFile(atPath path: String, withFilesAtPaths paths: [String]) -> Bool {
        do {
            let archive = try Dictionary(uniqueKeysWithValues: paths.map { path in
                let url = URL(fileURLWithPath: path)
                return (url.lastPathComponent, try Data(contentsOf: url))
            })
            try JSONEncoder().encode(archive).write(to: URL(fileURLWithPath: path))
            return true
        } catch {
            return false
        }
    }
}

// CRASH_ARCHIVE

@main private enum NagramiXCrashExportTest {
    static func main() throws {
        let date = Date(timeIntervalSince1970: 100)
        let report = CrashReport(
            id: "fixture",
            diagnosticJSON: Data("{}".utf8),
            metadata: CrashReportMetadata(applicationVersion: "1.0.8", buildVersion: "251", osVersion: "15.0", deviceType: "iPhone", architecture: "arm64"),
            intervalStart: date, intervalEnd: date, receivedAt: date, wasPresented: false
        )
        let archive = try JSONDecoder().decode([String: Data].self, from: crashReportArchive(report))
        precondition(Set(archive.keys) == ["crash.json", "metadata.json", "report.txt"])
        precondition(archive["crash.json"] == report.diagnosticJSON)
        precondition(archive["report.txt"] == Data(report.text.utf8))
        let metadata = try JSONSerialization.jsonObject(with: archive["metadata.json"]!) as! [String: Any]
        precondition(metadata["bundleId"] as? String == (Bundle.main.bundleIdentifier ?? "Unknown"))
        precondition(metadata["reportId"] as? String == report.id)
        precondition(metadata["receivedAt"] as? String == ISO8601DateFormatter().string(from: date))
        precondition(metadata["metadata"] as? [String: String] == [
            "applicationVersion": "1.0.8", "buildVersion": "251", "osVersion": "15.0", "deviceType": "iPhone",
        ])
        print("Verified crash export uses the native report and the existing three-file format")
    }
}
