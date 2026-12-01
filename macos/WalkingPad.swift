import AppKit
import Darwin
import WebKit

@main
final class WalkingPadApp: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    private var panelURL = URL(string: "http://127.0.0.1:5678/")!
    private var service: Process?
    private var serviceInput: Pipe?
    private var window: NSWindow?
    private let webView = WKWebView()
    private let connectionMessage = NSStackView()

    static func main() {
        let app = NSApplication.shared
        let delegate = WalkingPadApp()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        app.run()
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        if let url = Bundle.main.url(forResource: "WalkingPad", withExtension: "icns"),
           let icon = NSImage(contentsOf: url) {
            NSApp.applicationIconImage = icon
        }
        let arguments = CommandLine.arguments
        if arguments.count > 1, let url = URL(string: arguments[1]),
           url.scheme == "http", url.host == "127.0.0.1" {
            panelURL = url
        }
        if arguments.count > 2, let serverPID = pid_t(arguments[2]), serverPID > 0 {
            Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { timer in
                if kill(serverPID, 0) == -1 && errno == ESRCH {
                    timer.invalidate()
                    NSApp.terminate(nil)
                }
            }
        }

        let menu = NSMenu()
        let appItem = NSMenuItem()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Salir de WalkingPad", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        menu.addItem(appItem)
        NSApp.mainMenu = menu

        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 440, height: 480),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered, defer: false
        )
        window.title = "WalkingPad"
        window.minSize = NSSize(width: 350, height: 430)
        window.isReleasedWhenClosed = false
        window.center()
        self.window = window

        let content = NSView()
        window.contentView = content
        webView.navigationDelegate = self
        webView.translatesAutoresizingMaskIntoConstraints = false
        content.addSubview(webView)

        let label = NSTextField(labelWithString: "El servicio de WalkingPad no está disponible.")
        let retry = NSButton(title: "Reintentar", target: self, action: #selector(loadPanel))
        connectionMessage.orientation = .vertical
        connectionMessage.spacing = 12
        connectionMessage.addArrangedSubview(label)
        connectionMessage.addArrangedSubview(retry)
        connectionMessage.translatesAutoresizingMaskIntoConstraints = false
        connectionMessage.isHidden = true
        content.addSubview(connectionMessage)

        NSLayoutConstraint.activate([
            webView.topAnchor.constraint(equalTo: content.topAnchor),
            webView.bottomAnchor.constraint(equalTo: content.bottomAnchor),
            webView.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            connectionMessage.centerXAnchor.constraint(equalTo: content.centerXAnchor),
            connectionMessage.centerYAnchor.constraint(equalTo: content.centerYAnchor)
        ])
        if arguments.count == 1, Bundle.main.url(forResource: "service", withExtension: nil) != nil {
            startService()
        } else {
            loadPanel()
        }
        showWindow()
    }

    private func startService() {
        let files = FileManager.default
        let resources = Bundle.main.resourceURL!
        let support = files.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("WalkingPad")
        do {
            try files.createDirectory(at: support, withIntermediateDirectories: true)
            let config = support.appendingPathComponent("config.yaml")
            if !files.fileExists(atPath: config.path) {
                try files.copyItem(at: resources.appendingPathComponent("service/sample_config.yaml"), to: config)
            }
            let child = Process()
            let input = Pipe()
            let ready = Pipe()
            child.executableURL = resources.appendingPathComponent("runtime/bin/python3")
            child.arguments = ["-B", "-E", "-s", resources.appendingPathComponent("service/restserver.py").path,
                               "--host", "127.0.0.1", "--port", "5678", "--app-child"]
            child.currentDirectoryURL = support
            child.standardInput = input
            child.standardOutput = ready
            service = child
            serviceInput = input
            try child.run()
            DispatchQueue.global().async {
                let data = ready.fileHandleForReading.availableData
                DispatchQueue.main.async {
                    guard String(data: data, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) == "5678" else {
                        self.reportLaunchFailure()
                        return
                    }
                    self.loadPanel()
                    child.terminationHandler = { _ in
                        DispatchQueue.main.async { NSApp.terminate(nil) }
                    }
                }
            }
        } catch {
            reportLaunchFailure()
        }
    }

    private func reportLaunchFailure() {
        let alert = NSAlert()
        alert.messageText = "No se pudo abrir el servicio de WalkingPad."
        alert.informativeText = "Comprueba que el puerto 5678 está libre y vuelve a abrir la app."
        alert.runModal()
        NSApp.terminate(nil)
    }

    func applicationWillTerminate(_ notification: Notification) {
        try? serviceInput?.fileHandleForWriting.close()
        if let child = service, child.isRunning { child.waitUntilExit() }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }

    @objc private func loadPanel() {
        connectionMessage.isHidden = true
        webView.isHidden = false
        webView.load(URLRequest(url: panelURL, cachePolicy: .reloadIgnoringLocalCacheData))
    }

    private func showWindow() {
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let url = action.request.url
        let isLocalPanel = url?.scheme == panelURL.scheme && url?.host == panelURL.host && url?.port == panelURL.port
        decisionHandler(isLocalPanel ? .allow : .cancel)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!,
                 withError error: Error) {
        let networkError = error as NSError
        guard !(networkError.domain == NSURLErrorDomain && networkError.code == NSURLErrorCancelled) else { return }
        webView.isHidden = true
        connectionMessage.isHidden = false
    }
}
