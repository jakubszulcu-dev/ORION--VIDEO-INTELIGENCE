import Foundation

public enum ReportStoreError: LocalizedError {
    case unavailable, invalidFile, tooLarge
    public var errorDescription: String? {
        switch self {
        case .unavailable: return "Lokalny katalog raportu jest niedostępny."
        case .invalidFile: return "Zapisany raport jest nieprawidłowym plikiem."
        case .tooLarge: return "Raport przekracza limit rozmiaru."
        }
    }
}

/// Stores only the latest derived report inside the app container, not the input video.
public enum ReportStore {
    static let maximumBytes = 20 * 1024 * 1024

    public static func defaultURL() throws -> URL {
        guard let root = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first else {
            throw ReportStoreError.unavailable
        }
        return root.appendingPathComponent("ORION-video", isDirectory: true)
            .appendingPathComponent("latest-report.json")
    }

    public static func save(_ report: LocalReport, at url: URL) throws {
        guard url.isFileURL, url.pathExtension == "json" else { throw ReportStoreError.invalidFile }
        let bytes = try JSONEncoder().encode(report)
        guard bytes.count <= maximumBytes else { throw ReportStoreError.tooLarge }
        let directory = url.deletingLastPathComponent()
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true,
                                                attributes: [.posixPermissions: 0o700])
        #if os(iOS)
        var privateDirectory = directory
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try privateDirectory.setResourceValues(values)
        try bytes.write(to: url, options: [.atomic, .completeFileProtection])
        #else
        try bytes.write(to: url, options: [.atomic])
        #endif
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
    }

    public static func load(at url: URL) throws -> LocalReport? {
        guard url.isFileURL, url.pathExtension == "json" else { throw ReportStoreError.invalidFile }
        guard FileManager.default.fileExists(atPath: url.path) else { return nil }
        let info = try url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey])
        guard info.isRegularFile == true, info.isSymbolicLink != true,
              let size = info.fileSize, size > 0 else { throw ReportStoreError.invalidFile }
        guard size <= maximumBytes else { throw ReportStoreError.tooLarge }
        let bytes = try Data(contentsOf: url)
        guard bytes.count <= maximumBytes else { throw ReportStoreError.tooLarge }
        return try JSONDecoder().decode(LocalReport.self, from: bytes)
    }

    public static func delete(at url: URL) throws {
        guard url.isFileURL, url.pathExtension == "json" else { throw ReportStoreError.invalidFile }
        if FileManager.default.fileExists(atPath: url.path) {
            try FileManager.default.removeItem(at: url)
        }
    }
}
