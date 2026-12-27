import Foundation

struct Spec: Codable, Sendable {
    var takeouts = [String]()
    var selections = [String]()
    var parent = ""
    var counts = [Int]()
    var embed_gps = false
    var workers = 3
}

struct Request: Encodable, Sendable {
    let action: String
    var spec: Spec?
    var identity: String?
    var path: String?
}

struct Event: Decodable, Sendable {
    var event: String
    var spec: Spec?
    var message, identity, path, phase, eta: String?
    var approved, gps: Bool?
    var unique, duplicates, unmatched, other, needed, free, skipped, flagged, size: Int?
    var done, files, percent, part, parts: Int?
    var rate, fraction: Double?
}

final class EngineBridge: @unchecked Sendable {
    private let process = Process()
    private let state = NSLock()
    private var stopRequested = false
    private let input = Pipe()
    private let writes = DispatchQueue(label: "Gather.input")
    func send(_ request: Request) {
        writes.async { [self] in
            do {
                var line = try JSONEncoder().encode(request)
                line.append(10)
                try input.fileHandleForWriting.write(contentsOf: line)
            } catch { interrupt() }
        }
    }
    func interrupt() {
        state.withLock {
            guard !stopRequested else { return }
            stopRequested = true
            if process.isRunning { process.interrupt() }
        }
    }
    func start(_ request: Request, receive: @escaping @MainActor @Sendable (Event) -> Void) {
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let root = Bundle.main.bundleURL.deletingLastPathComponent()
            let output = Pipe(), errors = Pipe()
            process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
            process.arguments = ["-I","-B",root.appendingPathComponent("Gather/gui_bridge.py").path]
            process.currentDirectoryURL = root
            var env = ProcessInfo.processInfo.environment
            env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
            process.environment = env
            process.standardInput = input
            process.standardOutput = output
            process.standardError = errors
            var result = Event(event:"error",message:"Gather couldn’t start or lost its connection. Check Python 3 and keep Gather with its project files.")
            do {
                try state.withLock {
                    if stopRequested { throw CancellationError() }
                    try process.run()
                }
                DispatchQueue.global().async {
                    while true {
                        let data = errors.fileHandleForReading.availableData
                        if data.isEmpty { break }
                        try? FileHandle.standardError.write(contentsOf:data)
                    }
                }
                send(request)
                var buffer = Data()
                var last = Date.distantPast
                while true {
                    let data = output.fileHandleForReading.availableData
                    if data.isEmpty { break }
                    buffer.append(data)
                    while let end = buffer.firstIndex(of:10) {
                        let e = try JSONDecoder().decode(Event.self,from:buffer[..<end])
                        buffer.removeSubrange(...end)
                        switch e.event {
                        case "progress","source","inventory","preview":
                            if e.event == "progress" {
                                if Date().timeIntervalSince(last) < 0.15 && e.fraction != 1 { continue }
                                last = Date()
                            }
                            DispatchQueue.main.async { receive(e) }
                        default: result = e
                        }
                    }
                }
                process.waitUntilExit()
                if process.terminationStatus != 0 && result.event != "error" {
                    result = Event(event:"error",message:"Gather lost its connection. Check for saved work before starting again.")
                }
            } catch {
                try? input.fileHandleForWriting.close()
                interrupt()
                result = Event(event:"error",message:error.localizedDescription)
            }
            DispatchQueue.main.async { [result] in receive(result) }
        }
    }
}
