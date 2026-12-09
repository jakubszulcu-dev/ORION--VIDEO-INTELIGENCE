import SwiftUI
import UniformTypeIdentifiers
import OrionMedia

@main
struct OrionApp: App {
    var body: some Scene { WindowGroup { ContentView() } }
}

@MainActor
private enum StartupCleanup {
    private static var attempted = false

    static func run() throws {
        guard !attempted else { return }
        // Run only once before a view starts a job, including on multi-window devices.
        attempted = true
        try PrivateInput.removeAbandonedDirectories(in: FileManager.default.temporaryDirectory)
    }
}

struct ContentView: View {
    @State private var importing = false
    @State private var running = false
    @State private var progressLabel = ""
    @State private var progressFraction: Double?
    @State private var transcribeSpeech = true
    @State private var speechLanguage = "pl-PL"
    @State private var result: LocalReport?
    @State private var failure: String?
    @State private var storageWarning: String?
    @State private var reportPersisted = false
    @State private var task: Task<Void, Never>?

    var body: some View {
        NavigationStack {
            List {
                Button("Wybierz film") { importing = true }.disabled(running)
                Text("Lokalny prototyp: tekst i sugerowane etykiety wybranych klatek oraz opcjonalna transkrypcja mowy. Etykiety mogą być błędne; to nie jest pełna interpretacja filmu.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                Toggle("Rozpoznawaj mowę na urządzeniu", isOn: $transcribeSpeech)
                    .disabled(running)
                if transcribeSpeech {
                    Picker("Język nagrania", selection: $speechLanguage) {
                        Text("Polski").tag("pl-PL")
                        Text("Angielski").tag("en-US")
                        Text("Niemiecki").tag("de-DE")
                        Text("Francuski").tag("fr-FR")
                        Text("Włoski").tag("it-IT")
                        Text("Hiszpański").tag("es-ES")
                        Text("Portugalski").tag("pt-PT")
                    }.disabled(running)
                    Text("Jeśli ten język nie jest dostępny lokalnie, audio nie zostanie wysłane do sieci.")
                        .font(.footnote)
                }
                if running {
                    if let progressFraction {
                        ProgressView(progressLabel, value: progressFraction)
                    } else {
                        ProgressView(progressLabel)
                    }
                    Button("Anuluj") { task?.cancel() }
                }
                if let failure { Text(failure).foregroundStyle(.red) }
                if let storageWarning { Text(storageWarning).foregroundStyle(.orange) }
                if let result {
                    Text(reportPersisted ? "Ostatni raport zapisano lokalnie na urządzeniu." : "Bieżący raport jest tylko w pamięci aplikacji.")
                        .font(.footnote)
                    Text("Czas: \(result.duration, specifier: "%.1f") s")
                    ForEach(Array(result.frames.enumerated()), id: \.offset) { entry in
                        VStack(alignment: .leading) {
                            Text("\(entry.element.timestamp, specifier: "%.1f") s").bold()
                            Text(entry.element.text.isEmpty ? "Nie wykryto tekstu" : entry.element.text)
                            if !entry.element.sceneLabels.isEmpty {
                                Text("Sugerowane etykiety obrazu (mogą być błędne):")
                                    .font(.footnote)
                                ForEach(Array(entry.element.sceneLabels.enumerated()), id: \.offset) { label in
                                    Text("\(label.element.label) — ocena \(label.element.score, specifier: "%.2f")")
                                        .font(.footnote)
                                }
                            }
                            if let error = entry.element.sceneError {
                                Text(error).font(.footnote).foregroundStyle(.orange)
                            }
                        }
                    }
                    if let warning = result.transcriptionWarning {
                        Text(warning).foregroundStyle(.orange)
                    }
                    if let transcript = result.transcript {
                        let phrases = TranscriptFormatter.phrases(transcript)
                        Section("Transkrypcja") {
                            if phrases.isEmpty { Text("Nie otrzymano tekstu transkrypcji.") }
                            ForEach(Array(phrases.prefix(300).enumerated()), id: \.offset) { entry in
                                Text("\(entry.element.start, specifier: "%.1f") s — \(entry.element.text)")
                            }
                            if phrases.count > 300 {
                                Text("Pozostała transkrypcja znajduje się w udostępnionym raporcie.")
                            }
                        }
                    }
                    ShareLink("Udostępnij raport tekstowy", item: result.shareText).disabled(running)
                    Button("Usuń zapisany raport", role: .destructive) { removeReport() }.disabled(running)
                }
            }.navigationTitle("ORION")
            .onAppear {
                do {
                    try StartupCleanup.run()
                } catch {
                    storageWarning = "Nie udało się usunąć pozostałości poprzedniego przetwarzania."
                }
                restoreReport()
            }
            .fileImporter(isPresented: $importing, allowedContentTypes: [.movie]) { selection in
                switch selection {
                case .failure(let error): failure = error.localizedDescription
                case .success(let url):
                    running = true
                    progressLabel = "Kopiowanie filmu"
                    progressFraction = nil
                    failure = nil
                    let shouldTranscribe = transcribeSpeech
                    let language = speechLanguage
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
                                attributes: [.posixPermissions: 0o700, .protectionKey: FileProtectionType.complete]
                            )
                            defer {
                                do {
                                    try FileManager.default.removeItem(at: directory)
                                } catch {
                                    storageWarning = "Nie udało się usunąć tymczasowej kopii filmu. Spróbuj ponownie uruchomić aplikację."
                                }
                            }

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
                            progressLabel = "Analiza obrazu"
                            progressFraction = 0
                            let visual = try await LocalReport.analyze(staged) { completed, total in
                                await MainActor.run {
                                    progressLabel = "Analiza klatek: \(completed) / \(total)"
                                    progressFraction = Double(completed) / Double(max(total, 1))
                                }
                            }
                            if shouldTranscribe {
                                do {
                                    progressLabel = "Przygotowanie transkrypcji"
                                    progressFraction = nil
                                    let words = try await OfflineSpeech.transcribe(
                                        staged, language: language, temporaryDirectory: directory
                                    ) { completed, total in
                                        await MainActor.run {
                                            progressLabel = "Audio: \(completed) / \(total)"
                                            progressFraction = Double(completed) / Double(max(total, 1))
                                        }
                                    }
                                    try Task.checkCancellation()
                                    saveReport(visual.withTranscript(words, language: language))
                                } catch is CancellationError {
                                    throw CancellationError()
                                } catch let error as OfflineSpeechError {
                                    saveReport(visual.withTranscriptionWarning(error.localizedDescription))
                                } catch {
                                    saveReport(visual.withTranscriptionWarning("Nie udało się rozpoznać mowy lokalnie."))
                                }
                            } else {
                                saveReport(visual)
                            }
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

    private func restoreReport() {
        guard result == nil, !running else { return }
        do {
            result = try ReportStore.load(at: ReportStore.defaultURL())
            reportPersisted = result != nil
        } catch {
            storageWarning = "Nie udało się odczytać zapisanego raportu."
        }
    }

    private func saveReport(_ report: LocalReport) {
        result = report
        do {
            try ReportStore.save(report, at: ReportStore.defaultURL())
            reportPersisted = true
            storageWarning = nil
        } catch {
            reportPersisted = false
            storageWarning = "Nowy raport nie został zapisany. Poprzedni zapis może nadal istnieć."
        }
    }

    private func removeReport() {
        do {
            try ReportStore.delete(at: ReportStore.defaultURL())
            result = nil
            reportPersisted = false
            storageWarning = nil
        } catch {
            storageWarning = "Nie udało się usunąć zapisanego raportu."
        }
    }
}
