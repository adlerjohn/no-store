import Foundation
import CoreServices
import Darwin

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

let name = ".DS_Store"
let signature: [UInt8] = [0, 0, 0, 1, 66, 117, 100, 49] // Bud1
let packageSuffixes = [".app", ".bundle", ".framework", ".plugin", ".pkg",
    ".photoslibrary", ".photolibrary", ".musiclibrary", ".sparsebundle",
    ".xcodeproj", ".xcworkspace", ".pages", ".numbers", ".key", ".rtfd",
    ".backupdb", ".nosync", ".pvm", ".vmwarevm"]
let queue = DispatchQueue(label: "no-store.events", qos: .background)
let directoryFlags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW_ANY | O_CLOEXEC
let changes = FSEventStreamEventFlags(kFSEventStreamEventFlagItemCreated |
    kFSEventStreamEventFlagItemModified | kFSEventStreamEventFlagItemRenamed)

// Accessed on a single serial queue after initialization.
final class Cleaner {
    let root: String
    let device: dev_t
    let started: timespec
    private struct Cooldown {
        let until: DispatchTime
        let allowFollowUp: Bool
    }
    private var recent: [String: Cooldown] = [:]
    private var pending: Set<String> = []
    private let busyDelays = [1, 2, 4, 8, 16, 32, 60, 120, 240, 480]
    private var lastWarning: UInt64?
    private var nextPrune: UInt64 = 0

    init(_ path: String) {
        guard let canonical = realpath(path, nil) else { fail("Could not resolve directory") }
        defer { free(canonical) }
        root = String(cString: canonical)
        var info = stat()
        guard root != "/", stat(root, &info) == 0, info.st_uid == getuid(),
              info.st_mode & S_IFMT == S_IFDIR else {
            fail("Choose an existing directory owned by this user, other than /.")
        }
        device = info.st_dev
        var now = timespec()
        clock_gettime(CLOCK_REALTIME, &now)
        started = now
    }

    func warn(_ message: String) {
        let now = DispatchTime.now().uptimeNanoseconds
        if let last = lastWarning, now - last < 60_000_000_000 { return }
        lastWarning = now
        NSLog("no-store: %@", message)
    }

    func process(_ path: String, in folder: ProtectedFolder? = nil) {
        guard path.hasPrefix(root + "/"), path.hasSuffix("/" + name) else { return }
        let directory = String(path.dropLast(name.count + 1))
        let parts = directory.dropFirst(root.count).split(separator: "/")
        guard parts.first != "Library", parts.allSatisfy({ part in
            let lower = part.lowercased()
            return !lower.hasPrefix(".") && !packageSuffixes.contains(where: lower.hasSuffix)
        }) else { return }

        guard !pending.contains(directory) else { return }
        // Only an observed recreation arms a follow-up. A successful follow-up
        // gets a quiet cooldown so Finder cannot sustain a deletion loop.
        if let last = recent[directory], DispatchTime.now() < last.until {
            if last.allowFollowUp {
                schedule(directory, in: folder, at: last.until, followUp: true, busyAttempt: 0)
            }
            return
        }
        attempt(directory, in: folder, followUp: false, busyAttempt: 0)
    }

    private func schedule(_ directory: String, in folder: ProtectedFolder?,
                          at deadline: DispatchTime, followUp: Bool, busyAttempt: Int) {
        guard pending.count < 256, pending.insert(directory).inserted else { return }
        // Keep delayed work on the same serial queue. Never retain open files
        // or reuse validation results across a delay.
        (folder?.tasks ?? queue).asyncAfter(deadline: deadline) { [self] in
            pending.remove(directory)
            attempt(directory, in: folder, followUp: followUp, busyAttempt: busyAttempt)
        }
    }

    private func attempt(_ directory: String, in folder: ProtectedFolder?,
                         followUp: Bool, busyAttempt: Int) {
        guard folder?.skipped != true else { return }
        if recent.count >= 4096 {
            let now = DispatchTime.now()
            if now.uptimeNanoseconds < nextPrune { return }
            nextPrune = now.uptimeNanoseconds + 5_000_000_000
            recent = recent.filter { now < $0.value.until }
            if recent.count >= 4096 { return }
        }

        // Pin the directory and avoid following symbolic links at any depth.
        let parent = open(directory, directoryFlags)
        guard parent >= 0 else {
            if reportAccessFailure() { folder?.directoryDenied(directory) }
            return
        }
        defer { close(parent) }
        var info = stat()
        guard fstatat(parent, name, &info, AT_SYMLINK_NOFOLLOW) == 0,
              info.st_dev == device, info.st_uid == getuid(), info.st_nlink == 1,
              info.st_mode & S_IFMT == S_IFREG, info.st_size >= 8,
              info.st_birthtimespec.tv_sec > started.tv_sec ||
                (info.st_birthtimespec.tv_sec == started.tv_sec &&
                 info.st_birthtimespec.tv_nsec >= started.tv_nsec) else { return }

        // Close our own reader before the final identity check. Otherwise
        // AT_NODELETEBUSY would always report this file as busy.
        var current = stat()
        guard hasStoreHeader(parent, info),
              fstatat(parent, name, &current, AT_SYMLINK_NOFOLLOW) == 0,
              current.st_dev == info.st_dev, current.st_ino == info.st_ino,
              current.st_nlink == 1 else { return }
        if unlinkat(parent, name, AT_NODELETEBUSY) == 0 {
            recent[directory] = Cooldown(until: .now() + .seconds(60), allowFollowUp: !followUp)
        } else if errno == EBUSY {
            guard busyAttempt < busyDelays.count else { return }
            schedule(directory, in: folder, at: .now() + .seconds(busyDelays[busyAttempt]),
                     followUp: followUp, busyAttempt: busyAttempt + 1)
        } else {
            reportAccessFailure()
        }
    }

    private func hasStoreHeader(_ parent: Int32, _ info: stat) -> Bool {
        let fd = openat(parent, name, O_RDONLY | O_CLOEXEC | O_NONBLOCK | O_NOFOLLOW)
        guard fd >= 0 else { reportAccessFailure(); return false }
        defer { close(fd) }
        var current = stat()
        var bytes = [UInt8](repeating: 0, count: signature.count)
        return fstat(fd, &current) == 0 && current.st_ino == info.st_ino
            && current.st_dev == info.st_dev
            && read(fd, &bytes, signature.count) == signature.count && bytes == signature
    }

    @discardableResult
    func reportAccessFailure() -> Bool {
        guard errno == EACCES || errno == EPERM else { return false }
        warn("Access denied. Some folders may be protected by macOS.")
        return true
    }
}

guard (2...3).contains(CommandLine.arguments.count), getuid() != 0 else {
    fail("Usage: no-store <directory> [exclusions.json] (run as your login user)")
}
// A macOS privacy prompt can block open() indefinitely. Isolate each
// protected folder from normal cleanup, and bound queued work per folder.
final class ProtectedFolder {
    let worker = Cleaner(CommandLine.arguments[1])
    let pending = DispatchSemaphore(value: 256)
    let tasks = DispatchQueue(label: "no-store.protected", qos: .background)
    let root: String
    private let marker: String?
    // After initialization only the folder's serial queue reads or writes this.
    private(set) var skipped = false

    init(_ name: String, config: String?) {
        root = worker.root + "/" + name
        marker = config.map {
            URL(fileURLWithPath: $0).deletingLastPathComponent()
                .appendingPathComponent("denied-" + name).path
        }
        if let marker = marker {
            var info = stat()
            if lstat(marker, &info) == 0 {
                skipped = true
            } else if errno != ENOENT {
                skipped = true
                NSLog("no-store: Couldn't read folder settings. Skipping until restart.")
            }
        }
    }

    func directoryDenied(_ directory: String) {
        // A locked descendant alone must not disable a whole protected folder.
        // Only check the root after an access error, never at login.
        if directory != root {
            let fd = open(root, directoryFlags)
            if fd >= 0 { close(fd); return }
            guard errno == EPERM || errno == EACCES else { return }
        }
        skipped = true
        guard let marker = marker else { return }
        // Each queue creates its own marker without rewriting shared settings.
        let fd = open(marker, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0o600)
        if fd >= 0 {
            close(fd)
        } else if errno != EEXIST {
            NSLog("no-store: Couldn't save folder denial. Skipping until restart.")
        }
    }

    func submit(_ path: String) {
        guard pending.wait(timeout: .now()) == .success else {
            cleaner.warn("Protected folder backlog full. Some stores may remain.")
            return
        }
        tasks.async { [self] in
            defer { pending.signal() }
            guard !skipped else { return }
            worker.process(path, in: self)
        }
    }
}

let cleaner = Cleaner(CommandLine.arguments[1])
let config = CommandLine.arguments.dropFirst(2).first
let exclusions: Exclusions
do {
    exclusions = try Exclusions(root: cleaner.root, config: config)
} catch {
    fail("Cannot read exclusions. Refusing to run cleanup: " + error.localizedDescription)
}
let protected = ["Desktop", "Documents", "Downloads"].map {
    ProtectedFolder($0, config: config)
}
let flags = FSEventStreamCreateFlags(kFSEventStreamCreateFlagFileEvents |
                                    kFSEventStreamCreateFlagIgnoreSelf)
guard let stream = FSEventStreamCreate(nil, { _, _, count, paths, flags, _ in
    let items = paths.assumingMemoryBound(to: UnsafePointer<CChar>.self)
    for index in 0..<count {
        let event = flags[index]
        if event & FSEventStreamEventFlags(kFSEventStreamEventFlagMustScanSubDirs) != 0 {
            cleaner.warn("Events coalesced or lost. Some stores may remain.")
        }
        guard event & changes != 0,
              event & FSEventStreamEventFlags(kFSEventStreamEventFlagItemIsFile) != 0,
              let base = strrchr(items[index], 47), strcmp(base + 1, ".DS_Store") == 0,
              let path = String(validatingCString: items[index]),
              !exclusions.contains(path) else { continue }
        if let folder = protected.first(where: { exclusions.matches(path, prefix: $0.root + "/") }) {
            folder.submit(path)
        } else {
            cleaner.process(path)
        }
    }
}, nil, [cleaner.root] as CFArray, FSEventStreamEventId(kFSEventStreamEventIdSinceNow),
    2.0, flags) else { fail("Could not create FSEvents stream") }

if !FSEventStreamSetExclusionPaths(stream, exclusions.native as CFArray) {
    cleaner.warn("Native event filtering unavailable. Applying directory exclusions in the agent.")
}
FSEventStreamSetDispatchQueue(stream, queue)
guard FSEventStreamStart(stream) else { fail("Could not start FSEvents stream") }
FileHandle.standardOutput.write(Data("ready\n".utf8))
dispatchMain()
