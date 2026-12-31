import IPADropCore
import SwiftUI
import TandemCore
import UniformTypeIdentifiers

/// Takes an IPA, or an archive with one, from any app's share sheet, puts it in a-Shell mini's "BariStore Inbox" and opens BariStore with it.
@main
struct IPADropApp: App {
    @StateObject private var drop = Drop()

    // Unpacking a big 7z or rar may use most of what iOS allows the app.
    init() { SevenZip.memoryLimit = { UInt64(os_proc_available_memory()) / 10 * 7 } }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(drop)
                .onOpenURL { drop.receive($0) }
        }
    }
}

@MainActor
final class Drop: ObservableObject {
    /// baristore-files.py answers this address with the newest IPA of the inbox.
    static let link = URL(string: "ashellmini://baristore%20open%20ipa%20https://ipa-file.invalid/newest")!

    @Published var status = "Share an IPA or an archive with one to this app, or choose one."
    @Published var failed = false
    @Published var busy = false
    @Published var hasFolder = UserDefaults.standard.data(forKey: "folder") != nil
    @Published var choosingFolder = false
    /// The IPAs of an archive that has several, to pick one of.
    @Published var choices: [String] = []
    /// The archive needs a password. It is only kept until the IPA is sent.
    @Published var asksPassword = false
    @Published var wrongPassword = false
    private var archive: URL?
    private var entry: String?
    private var password: String?
    /// An IPA that came before the folder was chosen.
    private var waiting: URL?

    func receive(_ file: URL, entry: String? = nil, password: String? = nil) {
        guard !busy else { return }
        guard hasFolder else {
            waiting = file
            tell("Choose the BariStore Inbox folder first. The IPA is sent right after.")
            choosingFolder = true
            return
        }
        busy = true
        choices = []
        asksPassword = false
        tell("Getting \(entry.map { ($0 as NSString).lastPathComponent } ?? file.lastPathComponent)…")
        Task {
            do {
                let folder = try resolveFolder()
                let outcome = try await Task.detached { try Self.deliver(file, to: folder, entry: entry, password: password) }.value
                busy = false
                switch outcome {
                case .sent(let name):
                    self.password = nil
                    tell("Sent \(name). Opening BariStore…")
                    openBariStore()
                case .choose(let paths):
                    archive = file
                    self.password = password
                    choices = paths
                    tell("\(file.lastPathComponent) has \(paths.count) IPAs. Choose one.")
                case .password(let wrong):
                    archive = file
                    self.entry = entry
                    wrongPassword = wrong
                    asksPassword = true
                    tell(wrong ? "That password doesn't open \(file.lastPathComponent)." : "\(file.lastPathComponent) has a password.", failed: wrong)
                }
            } catch {
                busy = false
                tell(error.localizedDescription, failed: true)
            }
        }
    }

    func choose(_ path: String) {
        choices = []
        if let file = archive { receive(file, entry: path, password: password) }
    }

    func unlock(_ password: String) {
        if let file = archive, !password.isEmpty { receive(file, entry: entry, password: password) }
    }

    func choseFolder(_ result: Result<URL, Error>) {
        do {
            let url = try result.get()
            let open = url.startAccessingSecurityScopedResource()
            defer { if open { url.stopAccessingSecurityScopedResource() } }
            UserDefaults.standard.set(try url.bookmarkData(), forKey: "folder")
            hasFolder = true
            tell("Folder set: \(url.lastPathComponent)")
            if let file = waiting {
                waiting = nil
                receive(file)
            }
        } catch {
            tell(error.localizedDescription, failed: true)
        }
    }

    func openBariStore() {
        UIApplication.shared.open(Self.link) { opened in
            if !opened { self.tell("The IPA is in the inbox, but a-Shell mini did not open.", failed: true) }
        }
    }

    func tell(_ text: String, failed: Bool = false) {
        status = text
        self.failed = failed
    }

    private func resolveFolder() throws -> URL {
        guard let data = UserDefaults.standard.data(forKey: "folder") else { throw DropError("Choose the folder first.") }
        var stale = false
        do {
            let url = try URL(resolvingBookmarkData: data, bookmarkDataIsStale: &stale)
            if stale {
                let open = url.startAccessingSecurityScopedResource()
                defer { if open { url.stopAccessingSecurityScopedResource() } }
                if let fresh = try? url.bookmarkData() { UserDefaults.standard.set(fresh, forKey: "folder") }
            }
            return url
        } catch {
            UserDefaults.standard.removeObject(forKey: "folder")
            hasFolder = false
            throw DropError("The folder is gone. Choose it again.")
        }
    }

    nonisolated private static func deliver(_ file: URL, to folder: URL, entry: String?, password: String?) throws -> Delivery.Outcome {
        let fileOpen = file.startAccessingSecurityScopedResource()
        let folderOpen = folder.startAccessingSecurityScopedResource()
        defer {
            if fileOpen { file.stopAccessingSecurityScopedResource() }
            if folderOpen { folder.stopAccessingSecurityScopedResource() }
        }
        let outcome = try Delivery.send(file, to: folder, entry: entry, password: password)
        // iOS leaves its copy of a shared file in our Documents/Inbox.
        let fm = FileManager.default
        let own = fm.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("Inbox").resolvingSymlinksInPath().path
        if case .sent = outcome, file.resolvingSymlinksInPath().path.hasPrefix(own + "/") { try? fm.removeItem(at: file) }
        return outcome
    }
}

struct ContentView: View {
    @EnvironmentObject private var drop: Drop
    @State private var choosingFile = false
    @State private var password = ""

    var body: some View {
        NavigationStack {
            List {
                Section {
                    HStack(spacing: 12) {
                        if drop.busy {
                            ProgressView()
                        } else {
                            Image(systemName: drop.failed ? "exclamationmark.triangle.fill" : "shippingbox.fill")
                                .foregroundStyle(drop.failed ? .orange : .blue)
                        }
                        Text(drop.status)
                    }
                }
                if drop.asksPassword {
                    Section {
                        SecureField("Password", text: $password).onSubmit(unlock)
                        Button("Open", action: unlock).disabled(password.isEmpty)
                    } footer: {
                        Text("The password isn't saved.")
                    }
                }
                if !drop.choices.isEmpty {
                    Section("Send which one?") {
                        ForEach(drop.choices, id: \.self) { path in
                            Button(path) { drop.choose(path) }
                        }
                    }
                }
                Section {
                    Button("Choose a file…", systemImage: "doc") { choosingFile = true }
                        .fileImporter(isPresented: $choosingFile, allowedContentTypes: [.item]) { result in
                            switch result {
                            case .success(let url): drop.receive(url)
                            case .failure(let error): drop.tell(error.localizedDescription, failed: true)
                            }
                        }
                    Button("Open BariStore", systemImage: "arrow.up.forward.app") { drop.openBariStore() }
                }
                .disabled(drop.busy)
                Section {
                    Button(drop.hasFolder ? "Change folder…" : "Choose folder…", systemImage: "folder") { drop.choosingFolder = true }
                        .fileImporter(isPresented: $drop.choosingFolder, allowedContentTypes: [.folder]) { drop.choseFolder($0) }
                } footer: {
                    Text("On My iPhone › a-Shell mini › BariStore Inbox. You choose it once.")
                }
            }
            .navigationTitle("IPA Drop")
        }
    }

    private func unlock() {
        drop.unlock(password)
        password = ""
    }
}
