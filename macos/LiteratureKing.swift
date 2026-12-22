import AppKit
import WebKit

@main
final class LiteratureKing: NSObject, NSApplicationDelegate, NSWindowDelegate, WKUIDelegate,
                            WKNavigationDelegate, WKScriptMessageHandler {
    private let backend = Process()
    private let input = Pipe()
    private var window: NSWindow!
    private var view: WKWebView!
    private var location: URL?
    private var closing = false

    static func main() {
        let app = NSApplication.shared
        let delegate = LiteratureKing()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        withExtendedLifetime(delegate) { app.run() }
    }

    private func menu() {
        let bar = NSMenu()
        func submenu(_ name: String) -> NSMenu {
            let item = NSMenuItem()
            let menu = NSMenu(title: name)
            bar.addItem(item)
            item.submenu = menu
            return menu
        }
        let app = submenu("LiteratureKing")
        app.addItem(withTitle:"关于 LiteratureKing", action:#selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent:"")
        app.addItem(withTitle:"隐藏", action:#selector(NSApplication.hide(_:)), keyEquivalent:"h")
        app.addItem(withTitle:"退出 LiteratureKing", action:#selector(NSApplication.terminate(_:)), keyEquivalent:"q")
        let file = submenu("文件")
        file.addItem(withTitle:"在 Finder 中显示文献库", action:#selector(showFolder), keyEquivalent:"").target = self
        file.addItem(withTitle:"关闭", action:#selector(NSWindow.performClose(_:)), keyEquivalent:"w")
        let edit = submenu("编辑")
        for (title,key,action) in [("撤销","z","undo:"),("重做","Z","redo:"),("剪切","x","cut:"),
                                   ("复制","c","copy:"),("粘贴","v","paste:"),("全选","a","selectAll:")] {
            edit.addItem(withTitle:title,action:NSSelectorFromString(action),keyEquivalent:key)
        }
        NSApp.mainMenu = bar
    }

    @objc func showFolder() {
        let path = ProcessInfo.processInfo.environment["LITERATUREKING_HOME"] ??
            NSHomeDirectory() + "/Library/Application Support/LiteratureKing"
        NSWorkspace.shared.open(URL(fileURLWithPath:path))
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        menu()
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.userContentController.add(self, name:"saveText")
        view = WKWebView(frame:.zero, configuration:config)
        view.uiDelegate = self
        view.navigationDelegate = self
        window = NSWindow(contentRect:NSRect(x:0,y:0,width:1260,height:800),
                          styleMask:[.titled,.closable,.miniaturizable,.resizable],
                          backing:.buffered, defer:false)
        window.title = "LiteratureKing · 正在打开本地文献库…"
        window.minSize = NSSize(width:900,height:550)
        window.contentView = view
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("Library")
        #if LK_TEST
        window.orderFront(nil)
        DispatchQueue.main.asyncAfter(deadline:.now()+30) { exit(2) }
        #else
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        #endif
        let pipe = Pipe()
        backend.executableURL = Bundle.main.executableURL!.deletingLastPathComponent().appendingPathComponent("KingServer")
        backend.arguments = ["--serve"]
        backend.standardInput = input
        backend.standardOutput = pipe
        backend.terminationHandler = { process in
            DispatchQueue.main.async {
                if self.closing { return }
                if process.terminationStatus != 0 {
                    self.alert("无法继续运行。请确认没有其他文献库窗口，并检查磁盘空间和备份完整性。").runModal()
                }
                self.closing = true
                NSApp.terminate(nil)
            }
        }
        do { try backend.run() }
        catch {
            alert(error.localizedDescription).runModal()
            NSApp.terminate(nil)
            return
        }
        DispatchQueue.global().async {
            let bytes = pipe.fileHandleForReading.availableData
            guard let text = String(data:bytes,encoding:.utf8)?.trimmingCharacters(in:.whitespacesAndNewlines),
                  let url = URL(string:text), url.host == "127.0.0.1", url.scheme == "http", url.port != nil
            else { return }
            DispatchQueue.main.async {
                self.location = url
                self.view.load(URLRequest(url:url))
            }
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(action.request.url == location ? .allow : .cancel)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        window.title = "LiteratureKing · 我是文献大王"
        #if LK_TEST
        let sample = try! Data(contentsOf: Bundle.main.url(forResource:"sample",withExtension:"pdf")!)
        view.callAsyncJavaScript("""
          for(let i=0;i<100&&!document.querySelector('.cover h1');i++)
              await new Promise(resolve=>setTimeout(resolve,80))
          const heading=document.querySelector('.cover h1')?.textContent
          if(heading!=='文献概览'||!macOS||(await api('stats')).counts[0]!==0)return false
          const bytes=Uint8Array.from(atob(sample), c=>c.charCodeAt(0))
          const paper=await api('upload',{name:'article.pdf',project:'Sample'},new Blob([bytes]))
          const rendered=await Promise.race([paintPDF(paper.id,1,request),new Promise((_,fail)=>setTimeout(()=>fail('PDF timeout'),14000))])
          return rendered.canvas.width>0 && rendered.text.items.length>0
          """, arguments:["sample":sample.base64EncodedString()], in:nil, in:.page) { result in
            print("WebKit home, upload and PDF.js rendering:",result)
            if (try? result.get() as? Bool) != true { exit(3) }
            NSApp.terminate(nil)
        }
        #endif
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        NSApp.terminate(nil)
        return false
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if closing || !backend.isRunning { return .terminateNow }
        closing = true
        view.callAsyncJavaScript("if(typeof pending!=='undefined') await pending; return document.getElementById('saved')?.textContent !== '未保存，请导出'",
                                 arguments:[:], in:nil, in:.page) { result in
            if (try? result.get() as? Bool) != true {
                let a = self.alert("无法确认笔记已保存。仍要退出吗？")
                a.addButton(withTitle:"取消")
                a.addButton(withTitle:"退出")
                if a.runModal() != .alertSecondButtonReturn {
                    self.closing = false
                    sender.reply(toApplicationShouldTerminate:false)
                    return
                }
            }
            self.input.fileHandleForWriting.closeFile()
            sender.reply(toApplicationShouldTerminate:true)
        }
        return .terminateLater
    }

    func applicationWillTerminate(_ notification: Notification) {
        input.fileHandleForWriting.closeFile()
    }

    private func alert(_ text: String) -> NSAlert {
        let a = NSAlert()
        a.messageText = "LiteratureKing"
        a.informativeText = text
        return a
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage text: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        alert(text).runModal()
        completionHandler()
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage text: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = alert(text)
        a.addButton(withTitle:"确定")
        a.addButton(withTitle:"取消")
        completionHandler(a.runModal() == .alertFirstButtonReturn)
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt text: String,
                 defaultText: String?, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (String?) -> Void) {
        let a = alert(text)
        let field = NSTextField(frame:NSRect(x:0,y:0,width:360,height:26))
        field.stringValue = defaultText ?? ""
        a.accessoryView = field
        a.window.initialFirstResponder = field
        a.addButton(withTitle:"确定")
        a.addButton(withTitle:"取消")
        completionHandler(a.runModal() == .alertFirstButtonReturn ? field.stringValue : nil)
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = parameters.allowsDirectories
        completionHandler(panel.runModal() == .OK ? panel.urls : nil)
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, message.webView?.url == location,
              let values = message.body as? [String:String], let name = values["name"],
              ["我是文献大王.bib","阅读笔记.md","阅读笔记.html"].contains(name), let text = values["text"] else { return }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = name
        if panel.runModal() == .OK, let url = panel.url {
            do { try text.write(to:url,atomically:true,encoding:.utf8) }
            catch { alert(error.localizedDescription).runModal() }
        }
    }
}
