import Foundation

struct Exclusions {
    let native: [String]
    private let prefixes: [String]
    private let caseSensitive: Bool

    init(root: String, config: String?) throws {
        let url = URL(fileURLWithPath: root)
        caseSensitive = (try? url.resourceValues(forKeys: [.volumeSupportsCaseSensitiveNamesKey])
            .volumeSupportsCaseSensitiveNames) ?? false
        var paths: [String] = []
        if let config {
            do {
                let data = try Data(contentsOf: URL(fileURLWithPath: config))
                paths = try JSONDecoder().decode([String].self, from: data)
            } catch CocoaError.fileReadNoSuchFile {
                // No user exclusions until the first edit.
            }
        }
        guard paths.allSatisfy({ path in
            path.hasPrefix(root + "/") && !path.contains("\0") &&
            !path.split(separator: "/", omittingEmptySubsequences: false).dropFirst()
                .contains(where: { $0.isEmpty || $0 == "." || $0 == ".." })
        }) else { throw CocoaError(.fileReadCorruptFile) }

        // Keep broad, busy roots out of the stream itself when possible.
        // The component check in contains() always applies, even if macOS
        // rejects a native exclusion or a build directory does not exist yet.
        let candidates = [root + "/Library"] + paths +
            [".codex", ".cache", ".Trash", ".config", ".local", ".npm", ".swiftpm"]
                .map { root + "/" + $0 }
        var selected: [String] = []
        for path in candidates where selected.count < 8 {
            if !selected.contains(where: { path == $0 || path.hasPrefix($0 + "/") }) {
                selected.append(path)
            }
        }
        native = selected
        prefixes = paths.map { $0 + "/" }
    }

    func matches(_ path: String, prefix: String) -> Bool {
        if caseSensitive { return path.hasPrefix(prefix) }
        return path.range(of: prefix, options: [.anchored, .caseInsensitive]) != nil
    }

    func contains(_ path: String) -> Bool {
        prefixes.contains { matches(path, prefix: $0) }
    }
}
