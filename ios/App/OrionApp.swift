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
                if running {
                    ProgressView("Analiza lokalna")
                    Button("Anuluj") { task?.cancel() }
                }
                if let failure { Text(failure).foregroundStyle(.red) }
                if let result {
                    Text("Czas: \(result.duration, specifier: "%.1f") s")
                    ForEach(Array(result.frames.enumerated()), id: \.offset) { entry in
                        VStack(alignment: .leading) {
                            Text("\(entry.element.timestamp, specifier: "%.1f") s").bold()
                            Text(entry.element.text)
                        }
                    }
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
                            result = try await LocalReport.analyze(url)
                        } catch { failure = "Analiza nieukończona: \(error.localizedDescription)" }
                    }
                }
            }
        }
    }
}
