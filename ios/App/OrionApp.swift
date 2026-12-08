import SwiftUI
import UniformTypeIdentifiers
import OrionMedia

@main
struct OrionApp: App {
    var body: some Scene { WindowGroup { ContentView() } }
}

struct ContentView: View {
    @State private var importing = false
    @State private var running = false
    @State private var result: LocalReport?
    @State private var failure: String?
    @State private var task: Task<Void, Never>?

    var body: some View {
        NavigationStack {
            List {
                Button("Wybierz film") { importing = true }.disabled(running)
                Text("Prototyp lokalny: rozpoznaje tekst z wybranych klatek. Nie wykonuje jeszcze transkrypcji ani pełnej analizy filmu.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                if running {
                    ProgressView("Przetwarzanie lokalne")
                    Button("Anuluj") { task?.cancel() }
                }
                if let failure { Text(failure).foregroundStyle(.red) }
                if let result {
                    Text("Czas: \(result.duration, specifier: "%.1f") s")
                    ForEach(Array(result.frames.enumerated()), id: \.offset) { entry in
                        VStack(alignment: .leading) {
                            Text("\(entry.element.timestamp, specifier: "%.1f") s").bold()
                            Text(entry.element.text.isEmpty ? "Nie wykryto tekstu" : entry.element.text)
                        }
                    }
                    ShareLink("Udostępnij raport tekstowy", item: result.shareText)
                    Button("Usuń wynik", role: .destructive) { self.result = nil }
                }
            }.navigationTitle("ORION")
            .fileImporter(isPresented: $importing, allowedContentTypes: [.movie]) { selection in
                switch selection {
                case .failure(let error): failure = error.localizedDescription
                case .success(let url):
                    running = true
                    failure = nil
                    result = nil
                    task = Task {
                        let access = url.startAccessingSecurityScopedResource()
                        defer {
                            if access { url.stopAccessingSecurityScopedResource() }
                            running = false
                        }
                        do {
                            let directory = FileManager.default.temporaryDirectory
                                .appendingPathComponent("orion-" + UUID().uuidString, isDirectory: true)
                            try FileManager.default.createDirectory(
                                at: directory,
                                withIntermediateDirectories: false,
                                attributes: [.posixPermissions: 0o700]
                            )
                            defer { try? FileManager.default.removeItem(at: directory) }

                            // File copying is synchronous, so do it away from the UI.
                            let copyTask = Task.detached(priority: .userInitiated) {
                                try PrivateInput.stage(url, into: directory)
                            }
                            let staged = try await withTaskCancellationHandler {
                                try await copyTask.value
                            } onCancel: {
                                copyTask.cancel()
                            }
                            try Task.checkCancellation()
                            result = try await LocalReport.analyze(staged)
                        } catch is CancellationError {
                            failure = "Przetwarzanie anulowane."
                        } catch {
                            failure = "Przetwarzanie nieukończone: \(error.localizedDescription)"
                        }
                    }
                }
            }
        }
    }
}
