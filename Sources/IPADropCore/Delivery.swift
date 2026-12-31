import Foundation
import TandemCore

public struct DropError: LocalizedError {
    public let errorDescription: String?
    public init(_ text: String) { errorDescription = text }
}

/// Puts an IPA in BariStore's inbox: the file itself, or the IPA in a zip, 7z or rar.
public enum Delivery {
    public static let inboxName = "BariStore Inbox"

    public enum Outcome: Equatable, Sendable {
        case sent(String)
        /// The archive has several IPAs: ask, then send again with one of these paths.
        case choose([String])
        /// Ask for the archive's password, then send again with it. `wrong`: the one given doesn't open it.
        case password(wrong: Bool)
    }

    public static func send(_ file: URL, to chosen: URL, entry wanted: String? = nil, password: String? = nil) throws -> Outcome {
        let name = file.lastPathComponent
        let archive: ArchiveReader
        do {
            archive = try Archives.open(file, password: password)
        } catch let e as TandemError where e == .needsPassword || e == .wrongPassword {
            return .password(wrong: password != nil)
        } catch {
            throw DropError("\(name) is not an IPA or an archive that can be opened.")
        }
        // An IPA is a zip file with the app in Payload, whatever it is called.
        if try isZip(file), archive.entries.contains(where: { isAppInfo($0.path) }) {
            let own = isIPA(name) ? name : file.deletingPathExtension().lastPathComponent + ".ipa"
            try place(own, in: chosen) { try FileManager.default.copyItem(at: file, to: $0) }
            return .sent(own)
        }
        let found = archive.entries.filter { !$0.isDirectory && isIPA(last($0.path)) && !$0.path.hasPrefix("__MACOSX/") }
        guard !found.isEmpty else { throw DropError("There is no IPA in \(name).") }
        if wanted == nil, found.count > 1 { return .choose(found.map(\.path)) }
        guard let entry = wanted == nil ? found[0] : found.first(where: { $0.path == wanted }) else { throw DropError("That IPA is not in \(name).") }
        if entry.isEncrypted, password == nil { return .password(wrong: false) }
        let ipa = last(entry.path)
        do { try place(ipa, in: chosen) { part in
            guard FileManager.default.createFile(atPath: part.path, contents: nil) else { throw DropError("Can't write to the folder. Choose it again.") }
            let out = try FileHandle(forWritingTo: part)
            defer { try? out.close() }
            try archive.read(entry, password: password) { try out.write(contentsOf: $0) }
        } } catch let e as TandemError where e == .needsPassword || e == .wrongPassword {
            return .password(wrong: password != nil)
        }
        return .sent(ipa)
    }

    /// Written under a hidden name first: BariStore's add-on skips those, so it never sees half a file.
    private static func place(_ name: String, in chosen: URL, _ write: (URL) throws -> Void) throws {
        let fm = FileManager.default
        // a-Shell mini's own folder may have been chosen instead of the inbox in it.
        let inbox = chosen.lastPathComponent == inboxName ? chosen : chosen.appendingPathComponent(inboxName, isDirectory: true)
        try fm.createDirectory(at: inbox, withIntermediateDirectories: true)
        let part = inbox.appendingPathComponent(".ipadrop-" + UUID().uuidString)
        do {
            try write(part)
            let target = inbox.appendingPathComponent(name)
            if fm.fileExists(atPath: target.path) { try fm.removeItem(at: target) }
            try fm.moveItem(at: part, to: target)
        } catch {
            try? fm.removeItem(at: part)
            throw error
        }
    }

    /// The last part of a path in an archive, which can use either slash.
    private static func last(_ path: String) -> String { String(path.split(whereSeparator: { $0 == "/" || $0 == "\\" }).last ?? "") }
    private static func isIPA(_ name: String) -> Bool { name.lowercased().hasSuffix(".ipa") && !name.hasPrefix(".") }
    private static func isAppInfo(_ path: String) -> Bool {
        let p = path.split(separator: "/")
        return p.count == 3 && p[0] == "Payload" && p[1].hasSuffix(".app") && p[2] == "Info.plist"
    }
    private static func isZip(_ file: URL) throws -> Bool {
        let h = try FileHandle(forReadingFrom: file)
        defer { try? h.close() }
        return try h.read(upToCount: 4) == Data([0x50, 0x4B, 0x03, 0x04])
    }
}
