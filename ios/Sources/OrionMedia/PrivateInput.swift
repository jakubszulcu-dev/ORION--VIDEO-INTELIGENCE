import Foundation

public enum PrivateInput {
    /// Call once at process startup, before starting any new processing jobs.
    /// Only private Orion working directories with a valid UUID name are removed.
    @discardableResult
    public static func removeAbandonedDirectories(in root: URL) throws -> Int {
        guard root.isFileURL else { throw MediaError.invalidInput }
        let manager = FileManager.default
        let entries = try manager.contentsOfDirectory(
            at: root, includingPropertiesForKeys: [.isDirectoryKey, .isSymbolicLinkKey]
        )
        var removed = 0
        for entry in entries {
            let name = entry.lastPathComponent
            guard name.hasPrefix("orion-"),
                  UUID(uuidString: String(name.dropFirst("orion-".count))) != nil else { continue }
            let values = try entry.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey])
            guard values.isDirectory == true, values.isSymbolicLink != true else { continue }
            try manager.removeItem(at: entry)
            removed += 1
        }
        return removed
    }

    public static func stage(_ source: URL, into directory: URL) throws -> URL {
        guard source.isFileURL, directory.isFileURL else { throw MediaError.invalidInput }
        let info = try source.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey])
        guard info.isRegularFile == true, info.isSymbolicLink != true else { throw MediaError.invalidInput }
        let target = directory.appendingPathComponent(UUID().uuidString)
            .appendingPathExtension(String(source.pathExtension.prefix(12)))
        let manager = FileManager.default
        guard manager.createFile(atPath: target.path, contents: nil, attributes: [.posixPermissions: 0o600])
        else { throw MediaError.invalidInput }
        var completed = false
        defer { if !completed { try? manager.removeItem(at: target) } }
        let input = try FileHandle(forReadingFrom: source)
        defer { try? input.close() }
        let output = try FileHandle(forWritingTo: target)
        defer { try? output.close() }
        var total = 0
        while let chunk = try input.read(upToCount: 1024 * 1024), !chunk.isEmpty {
            try Task.checkCancellation()
            total += chunk.count
            guard total <= 2_147_483_648 else { throw MediaError.invalidInput }
            try output.write(contentsOf: chunk)
        }
        guard total > 0 else { throw MediaError.invalidInput }
        try output.synchronize()
        completed = true
        return target
    }
}
