import SwiftUI

extension View {
    @ViewBuilder
    func onValueChange<Value: Equatable>(of value: Value, perform action: @escaping (Value, Value) -> Void) -> some View {
        if #available(macOS 14.0, *) {
            onChange(of: value, action)
        } else {
            onChange(of: value) { [value] next in action(value, next) }
        }
    }

    @ViewBuilder
    func onActivityKey(_ action: @escaping @MainActor () -> Void) -> some View {
        if #available(macOS 14.0, *) {
            onKeyPress(phases: .down) { _ in
                action()
                return .ignored
            }
        } else {
            background(KeyActivityMonitor(action: action))
        }
    }

    @ViewBuilder
    func bounceWhenScrollable() -> some View {
        if #available(macOS 13.3, *) {
            scrollBounceBehavior(.basedOnSize)
        } else {
            // Use the underlying macOS scroll view's automatic elasticity.
            self
        }
    }

    @ViewBuilder
    func paperSheet() -> some View {
        if #available(macOS 13.3, *) {
            presentationBackground(Color.paper)
        } else {
            // Extend the sheet's existing paper background through its insets.
            background(Color.paper.ignoresSafeArea())
        }
    }
}

@available(macOS, obsoleted: 14.0)
private struct KeyActivityMonitor: NSViewRepresentable {
    let action: @MainActor () -> Void

    final class MonitorView: NSView {
        var action: (@MainActor () -> Void)?
        var monitor: Any?

        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            stop()
            guard window != nil else { return }
            monitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] event in
                if let self, event.window === self.window, !event.isARepeat {
                    self.action?()
                }
                return event
            }
        }

        func stop() {
            if let monitor { NSEvent.removeMonitor(monitor) }
            monitor = nil
        }
    }

    func makeNSView(context: Context) -> MonitorView { MonitorView() }
    func updateNSView(_ view: MonitorView, context: Context) { view.action = action }
    static func dismantleNSView(_ view: MonitorView, coordinator: ()) { view.stop() }
}
