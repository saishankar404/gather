import SwiftUI

@MainActor final class AppDelegate: NSObject, NSApplicationDelegate {
    let model = GatherModel()
    func applicationShouldTerminate(_ sender:NSApplication) -> NSApplication.TerminateReply {
        if model.busy {
            NSSound.beep()
            sender.windows.first?.makeKeyAndOrderFront(nil)
            return .terminateCancel
        }
        return .terminateNow
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
}

@main struct GatherApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    var body: some Scene {
        Window("Gather",id:"gather") { ContentView(m:delegate.model) }
            .windowStyle(.hiddenTitleBar)
            .windowResizability(.contentSize)
            .commands { GatherCommands(m:delegate.model) }
    }
}
struct GatherCommands: Commands {
    @ObservedObject var m:GatherModel
    var body:some Commands {
        CommandGroup(replacing:.newItem) {
            Button("Verify library…") { m.verify() }.keyboardShortcut("v",modifiers:[.command,.shift]).disabled(m.busy || m.sheet)
            Button("New library") { m.sources = []; m.spec = Spec(); m.run("inspect") }
                .keyboardShortcut("n").disabled(m.busy || m.sheet)
        }
    }
}
