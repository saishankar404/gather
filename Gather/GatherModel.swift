import SwiftUI

enum Screen { case launch, scan, preview, merge, done, checkpoint, error, verified }
enum Kind: Int { case takeout, folder, files }
struct Source: Identifiable {
    let kind: Kind
    var paths: [String]
    var id: String { paths[0] }
    var name: String { paths.count > 1 ? "\(paths.count.formatted()) files" : URL(fileURLWithPath:id).lastPathComponent }
    var label: String { ["Takeout","Folder",paths.count == 1 ? "File":""][kind.rawValue] }
    var root: String { kind == .files ? URL(fileURLWithPath:id).deletingLastPathComponent().path : id }
}
func amount(_ bytes:Int) -> (value:String,unit:String) {
    let units = ["B","KB","MB","GB","TB","PB","EB"]
    var value = Double(bytes), index = 0
    while value >= 1000 && index < units.count-1 { value /= 1000; index += 1 }
    return (value.formatted(.number.precision(.fractionLength(0...1))),units[index])
}
func gb(_ n:Int?) -> String {
    guard let n else { return "—" }
    let a = amount(n)
    return a.value+" "+a.unit
}

@MainActor final class GatherModel: ObservableObject {
    @Published var screen = Screen.launch
    @Published var sources = [Source]()
    @Published var spec = Spec()
    @Published var sheet = false
    @Published var busy = false
    @Published var stopping = false
    private(set) var interrupted = false
    @Published var report = Event(event:"")
    @Published var stats = Event(event:"")
    @Published var meter = Event(event:"")
    @Published var fractions = [String:Double]()
    @Published var verifying = false
    private var previousEntries = 0
    @Published var scanned = 0
    private var current = Event(event:"")
    private var worker: EngineBridge?
    func choose(_ kind:Kind? = nil) {
        let panel = NSOpenPanel()
        switch kind {
        case .takeout: panel.message = "Choose a folder of numbered Takeout ZIPs."
        case .folder: panel.message = "Choose photo folders. Gather includes subfolders."
        case .files: panel.message = "Choose photos, videos and any matching JSON files."
        case nil: panel.message = "Choose a folder outside your sources."
        }
        panel.prompt = kind == nil ? "Choose":"Add"
        panel.canChooseFiles = kind == .files
        panel.canChooseDirectories = !panel.canChooseFiles
        panel.allowsMultipleSelection = kind != nil
        panel.canCreateDirectories = kind == nil
        guard panel.runModal() == .OK else { return }
        guard let kind else { spec.parent = panel.url!.path; return }
        for url in panel.urls {
            let path = url.standardizedFileURL.path
            if sources.contains(where:{$0.paths.contains(path)}) { continue }
            if kind == .files, let i = sources.firstIndex(where:{$0.kind == .files && $0.root == url.deletingLastPathComponent().path}) {
                sources[i].paths.append(path)
            } else { sources.append(Source(kind:kind,paths:[path])) }
        }
    }
    func configure() {
        let roots = sources.filter{$0.kind == .takeout}.map(\.id)
        if roots != spec.takeouts { spec.counts = Array(repeating:0,count:roots.count) }
        spec.takeouts = roots
        spec.selections = sources.filter{$0.kind != .takeout}.flatMap(\.paths)
        sheet = true
    }
    func verify() {
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.message = "Choose the Merged folder for your library."
        p.prompt = "Verify"
        if p.runModal() == .OK { run("verify", path:p.url!.path) }
    }
    func run(_ action:String, path:String? = nil) {
        guard !busy else { return }
        sheet = false
        busy = true
        stopping = false
        verifying = action == "verify"
        if ["start","resume","verify"].contains(action) {
            meter = Event(event:"")
            stats = Event(event:"")
            fractions = [:]
            previousEntries = 0
            scanned = 0
            current = Event(event:"")
            screen = verifying ? .merge : .scan
        }
        let bridge = EngineBridge()
        worker = bridge
        bridge.start(Request(action:action,spec:action == "start" ? spec:nil,identity:report.identity,path:path)) { [weak self] e in self?.accept(e) }
    }
    func accept(_ e:Event) {
        switch e.event {
        case "source": previousEntries = scanned; current = e
        case "progress":
            meter = e
            if e.phase?.hasPrefix("Scan") == true, let root = current.path {
                scanned = previousEntries + (e.done ?? 0)
                fractions[root] = (Double(current.part ?? 0)+(e.fraction ?? 0))/Double(current.parts ?? 1)
            }
            if ["Recovery","Merge","Verify","Originals"].contains(e.phase) { screen = .merge }
        case "inventory": stats = e
        case "preview":
            if stopping { worker?.send(Request(action:"cancel")) }
            else { screen = .preview }
        default:
            busy = false
            interrupted = stopping && e.event == "error"
            stopping = false
            worker = nil
            report = e
            switch e.event {
            case "ready": screen = .launch
            case "checkpoint":
                if let job = e.spec {
                    spec = job
                    sources = job.takeouts.map{Source(kind:.takeout,paths:[$0])}
                    for path in job.selections {
                        let kind:Kind = URL(fileURLWithPath:path).hasDirectoryPath ? .folder : .files
                        sources.append(Source(kind:kind,paths:[path]))
                    }
                }
                screen = .checkpoint
            case "complete": screen = .done
            case "verified": screen = .verified
            default: screen = .error
            }
        }
    }
    func build() {
        guard screen == .preview && !stopping else { return }
        screen = .merge
        worker?.send(Request(action:"MERGE"))
    }
    func stop() {
        guard busy && !stopping else { return }
        stopping = true
        if screen == .preview { worker?.send(Request(action:"cancel")) }
        else { worker?.interrupt() }
    }
    func open(_ file:String = "") {
        guard let path = report.path else { return }
        NSWorkspace.shared.open(URL(fileURLWithPath:path).appendingPathComponent(file))
    }
}
