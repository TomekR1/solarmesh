import Cocoa
import Darwin

final class Updater: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let win = NSWindow(contentRect: NSRect(x:0,y:0,width:536,height:348),styleMask:[.titled,.closable,.miniaturizable],backing:.buffered,defer:false)
    let address=NSTextField(frame:NSRect(x:279,y:289,width:149,height:25))
    let change=NSButton(title:"Połącz",target:nil,action:nil)
    let secret = NSSecureTextField(frame:NSRect(x:28,y:83,width:274,height:28))
    let action = NSButton(title:"Czekam na Wi-Fi",target:nil,action:nil)
    let bar = NSProgressIndicator(frame:NSRect(x:28,y:139,width:480,height:14))
    var message:NSTextField!, heading:NSTextField!, note:NSTextField!
    var child: Process?
    var input: Pipe?
    var mode = "wait"
    var flashing = false
    var version = ""
    var total = 1306368.0
    @discardableResult func label(_ text:String,_ y:Int,_ h:Int,_ size:CGFloat,_ bold:Bool=false)->NSTextField {
        let v = NSTextField(wrappingLabelWithString:text)
        v.frame = NSRect(x:28,y:y,width:480,height:h)
        v.font = .systemFont(ofSize:size,weight:bold ? .semibold : .regular)
        v.textColor = bold ? .labelColor : .secondaryLabelColor
        win.contentView!.addSubview(v)
        return v
    }
    func applicationDidFinishLaunching(_ notification:Notification) {
        win.delegate=self
        win.title="SolarMesh OTA"
        win.isReleasedWhenClosed=false
        label("SQ6RT Solar",291,24,17,true)
        address.stringValue="192.168.0.111"
        address.placeholderString="Adres ze svc status"
        address.toolTip="Adres IPv4 stacji z odpowiedzi na svc status"
        address.target=self
        address.action=#selector(reconnect)
        change.frame=NSRect(x:432,y:286,width:82,height:31)
        change.bezelStyle = .rounded
        change.target=self
        change.action=#selector(reconnect)
        win.contentView!.addSubview(address)
        win.contentView!.addSubview(change)
        label("ESP32-C3   ·   E22P   ·   Aktualizacja do 6.6-rc6H5   ·   1,25 MiB",267,21,13)
        heading=label("",221,26,16,true)
        message=label("",161,58,13)
        note=label("Hasło wpisujesz tylko na tym Macu. Aplikacja go nie zapisuje.\nPrzed wgraniem zamknij karty panelu WWW.",18,46,12)
        secret.placeholderString="Hasło WWW konta admin"
        secret.controlSize = .large
        action.frame=NSRect(x:310,y:79,width:202,height:36)
        action.bezelStyle = .rounded
        action.controlSize = .large
        action.target=self
        action.action=#selector(press)
        action.keyEquivalent="\r"
        for v in [bar,secret,action] as [NSView] {win.contentView!.addSubview(v)}
        win.center()
        win.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        start()
    }
    @objc func reconnect() {
        guard mode=="wait" || mode=="error" || mode=="login" else {return}
        start()
    }
    func start() {
        if child?.isRunning==true {child?.terminate()}
        address.isEnabled=true
        change.isEnabled=true
        action.keyEquivalent="\r"
        note.stringValue="Hasło wpisujesz tylko na tym Macu. Aplikacja go nie zapisuje.\nPrzed wgraniem zamknij karty panelu WWW."
        mode="wait"
        flashing=false
        heading.stringValue="Sprawdzam połączenie z dachem"
        heading.textColor = .labelColor
        message.stringValue="Czekam na odpowiedź panelu przez Wi-Fi. Zapis jeszcze się nie rozpoczął."
        secret.stringValue=""
        secret.isEnabled=false
        action.title="Czekam na Wi-Fi"
        action.isEnabled=false
        bar.isIndeterminate=true
        bar.startAnimation(nil)
        let p=Process(), out=Pipe(), pipe=Pipe()
        input=pipe
        child=p
        let dir=Bundle.main.resourceURL!
        p.executableURL=URL(fileURLWithPath:"/usr/bin/python3")
        p.arguments=["-E","-B","-u",dir.appendingPathComponent("worker.py").path,address.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)]
        p.currentDirectoryURL=dir
        p.standardOutput=out
        p.standardError=FileHandle.nullDevice
        p.standardInput=pipe
        do {try p.run()} catch {failed("Nie można uruchomić aktualizatora na tym Macu.");return}
        DispatchQueue.global().async {
            var pending=Data()
            while true {
                let part=out.fileHandleForReading.availableData
                if part.isEmpty {break}
                pending.append(part)
                while let i=pending.firstIndex(of:10) {
                    let line=pending.prefix(upTo:i)
                    if let obj=try? JSONSerialization.jsonObject(with:line) as? [String:Any] {
                        DispatchQueue.main.async {if self.child === p { self.show(obj) }}
                    }
                    pending.removeSubrange(...i)
                }
            }
            DispatchQueue.main.async {
                if self.child === p && self.mode != "done" && self.mode != "error" {
                    self.failed("Aktualizator zakończył pracę bez potwierdzenia. Sprawdź stan stacji.")
                }
            }
        }
    }
    func failed(_ text:String) {
        flashing=false
        mode="error"
        address.isEnabled=true
        change.isEnabled=true
        bar.stopAnimation(nil)
        heading.stringValue="Nie potwierdzono aktualizacji"
        heading.textColor = .systemOrange
        message.stringValue=text
        action.title="Spróbuj ponownie"
        action.isEnabled=true
        secret.isEnabled=false
        secret.stringValue=""
    }
    func show(_ obj:[String:Any]) {
        let text=obj["text"] as? String ?? ""
        message.stringValue=text
        switch obj["kind"] as? String {
        case "error":failed(text)
        case "password":
            bar.stopAnimation(nil)
            mode="login"
            heading.stringValue="Panel odpowiada"
            action.title="Sprawdź wersję"
            action.isEnabled=true
            secret.isEnabled=true
            win.makeFirstResponder(secret)
            NSApp.requestUserAttention(.informationalRequest)
        case "version": version=obj["version"] as? String ?? ""
        case "confirm":
            total=obj["size"] as? Double ?? total
            bar.stopAnimation(nil)
            mode="confirm"
            heading.stringValue=version+"   →   6.6-rc6H5"
            action.title="Wgraj i uruchom"
            action.keyEquivalent=""
            action.isEnabled=true
        case "progress":
            bar.isIndeterminate=false
            bar.maxValue=total
            bar.doubleValue=obj["value"] as? Double ?? 0
            heading.stringValue="Wgrywam 6.6-rc6H5"
        case "done":
            flashing=false
            mode="done"
            bar.stopAnimation(nil)
            bar.isIndeterminate=false
            bar.maxValue=total
            bar.doubleValue=total
            heading.stringValue="Gotowe   ·   "+(obj["version"] as? String ?? "")
            heading.textColor = .systemGreen
            action.title="Zamknij"
            action.isEnabled=true
            note.stringValue="Możesz już otworzyć panel WWW."
            NSApp.requestUserAttention(.informationalRequest)
        default: break
        }
    }
    @objc func press() {
        if mode=="error" {start();return}
        if mode=="done" {win.close();return}
        var command:[String:String]
        if mode=="login" {
            guard !secret.stringValue.isEmpty else {win.makeFirstResponder(secret);return}
            command=["action":"login","password":secret.stringValue]
            secret.stringValue=""
            secret.isEnabled=false
            heading.stringValue="Sprawdzam wersję stacji"
            message.stringValue="Łączę się z panelem WWW."
        } else if mode=="confirm" {
            command=["action":"install"]
            flashing=true
            heading.stringValue="Przygotowuję aktualizację"
            note.stringValue="Nie odłączaj zasilania stacji. Pozostaw Maca włączonego do czasu potwierdzenia rozruchu."
        } else {return}
        mode="busy"
        address.isEnabled=false
        change.isEnabled=false
        action.isEnabled=false
        action.title=flashing ? "Trwa aktualizacja…" : "Sprawdzam…"
        bar.startAnimation(nil)
        do {
            var data=try JSONSerialization.data(withJSONObject:command)
            data.append(10)
            try input?.fileHandleForWriting.write(contentsOf:data)
        } catch {failed("Przerwano połączenie z aktualizatorem.")}
    }
    func windowShouldClose(_ sender:NSWindow)->Bool {
        if !flashing {return true}
        let a=NSAlert()
        a.messageText="Trwa aktualizacja dachu"
        a.informativeText="Zamknięcie przerwie transfer lub sprawdzanie rozruchu."
        a.addButton(withTitle:"Kontynuuj aktualizację")
        a.addButton(withTitle:"Zamknij")
        return a.runModal() == .alertSecondButtonReturn
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
    func applicationWillTerminate(_ notification: Notification) {
        input?.fileHandleForWriting.closeFile()
        if child?.isRunning==true {child?.terminate()}
    }
}
signal(SIGPIPE,SIG_IGN)
let app=NSApplication.shared
let delegate=Updater()
app.delegate=delegate
app.setActivationPolicy(.regular)
app.run()
