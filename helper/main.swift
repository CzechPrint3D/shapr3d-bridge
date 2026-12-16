// Bridge Helper for Shapr3D: the only part of the bridge that needs macOS permissions.
//
// It talks to Shapr3D and nothing else, and it only performs the actions listed in `menuActions` and `dialogButtons`
// (plus items of the View menu). It cannot delete, share, publish or rename anything. Any program of the same user can start it, so
// keep that list short, and always sign it with the hardened runtime (build.sh), which keeps foreign code out of this process.
//
// Usage: helper --in steps.json --out result.json. The workflows (import, export) live in Python (app.py) on purpose:
// the app is ad-hoc signed, so macOS asks for both permissions again whenever this binary changes.
import AppKit
import ApplicationServices
import ScreenCaptureKit

let target = "com.shapr3d.shapr"
typealias Dict = [String: Any]
struct Failure: Error { let code: String, text: String; init(_ c: String, _ t: String) { code = c; text = t } }

/// Menu actions by name -> localization keys of the path in Shapr3D's own Localizable.strings.
let menuActions: [String: [String]] = {
    var m = ["undo": ["Menubar.Edit.title", "General.undo"], "redo": ["Menubar.Edit.title", "General.redo"],
             "close_project": ["Menubar.File.title", "Menubar.File.closeProject"]]
    for (f, k) in ["shapr": "Shapr", "step": "Step", "stl": "Stl", "3mf": "ThreeMF", "iges": "Iges", "parasolid": "Parasolid",
                   "obj": "Obj", "glb": "Gltf", "usdz": "Usdz", "svg": "Svg", "pdf": "Pdf"] {
        m["export_\(f)"] = ["Menubar.File.title", "Menubar.File.exportTo", "Export.\(k).shortTitle"]
    }
    return m
}()
/// Dialog buttons by name -> localization keys (any of them) and a fixed accessibility identifier if there is one.
let dialogButtons: [String: (keys: [String], id: String?)] = [
    "import": (["ImportExport.Import.title"], "com.shapr3d.shapr.accessibility.import.preferences.button.done"),
    "new_project": (["Import.Location.new"], nil), "current_project": (["Import.Location.current"], nil),
    "cancel": (["General.cancel"], nil), "ok": (["General.ok", "Alert.ok"], nil),
]

func clean(_ s: String) -> String {
    var t = s.trimmingCharacters(in: .whitespacesAndNewlines)
    while let c = t.last, c == "…" || c == "." || c == " " { t.removeLast() }
    return t.lowercased()
}

// MARK: - Accessibility
func attr(_ e: AXUIElement, _ n: String) -> AnyObject? {
    var v: CFTypeRef?
    return AXUIElementCopyAttributeValue(e, n as CFString, &v) == .success ? v : nil
}
func text(_ e: AXUIElement, _ n: String) -> String? { (attr(e, n) as? String).flatMap { $0.isEmpty ? nil : $0 } }
func children(_ e: AXUIElement) -> [AXUIElement] { attr(e, kAXChildrenAttribute) as? [AXUIElement] ?? [] }
func role(_ e: AXUIElement) -> String { text(e, kAXRoleAttribute) ?? "" }
func id(_ e: AXUIElement) -> String? { text(e, kAXIdentifierAttribute) }
func labels(_ e: AXUIElement) -> [String] { [kAXTitleAttribute, kAXDescriptionAttribute, kAXValueAttribute].compactMap { text(e, $0) } }
func enabled(_ e: AXUIElement) -> Bool { (attr(e, kAXEnabledAttribute) as? Bool) ?? true }

func process() throws -> NSRunningApplication {
    for _ in 0..<5 {  // once in a while macOS does not list a running app for a moment
        if let a = NSRunningApplication.runningApplications(withBundleIdentifier: target).first { return a }
        usleep(60_000)
    }
    throw Failure("not_running", "Shapr3D is not running")
}
func app() throws -> AXUIElement {
    let p = try process()
    guard AXIsProcessTrusted() else { throw Failure("no_accessibility", "the helper does not have the Accessibility permission") }
    let e = AXUIElementCreateApplication(p.processIdentifier)
    AXUIElementSetMessagingTimeout(e, 6)
    return e
}
func windows() throws -> [AXUIElement] { attr(try app(), kAXWindowsAttribute) as? [AXUIElement] ?? [] }
func savePanel() throws -> AXUIElement? { try windows().first { id($0) == "save-panel" } }
func sheets() throws -> [AXUIElement] { try windows().flatMap(children).filter { role($0) == kAXSheetRole } }

/// Breadth-first search; stops at `max` hits, 8000 elements or 10 s.
func find(in roots: [AXUIElement], max: Int = 1, _ match: (AXUIElement) -> Bool) -> [AXUIElement] {
    var queue = roots, hits: [AXUIElement] = [], i = 0
    let end = Date().addingTimeInterval(10)
    while i < queue.count, i < 8000, hits.count < max, Date() < end {
        let e = queue[i]; i += 1
        if match(e) { hits.append(e) }
        queue += children(e)
    }
    return hits
}
func press(_ e: AXUIElement) throws {
    let r = AXUIElementPerformAction(e, kAXPressAction as CFString)
    // cannotComplete: the action opened something modal and the app did not answer in time; the next step verifies the effect
    if r != .success && r != .cannotComplete { throw Failure("press_failed", "pressing the control failed (AX error \(r.rawValue))") }
}

// MARK: - Shapr3D's own translations, so the helper works in every language of the app
enum Words {
    static var tables: [(String, [String: String])] = []
    static func table(_ u: URL) -> [String: String] {
        (NSDictionary(contentsOf: u.appendingPathComponent("Localizable.strings")) as? [String: Any])?.compactMapValues { $0 as? String } ?? [:]
    }
    /// The language that matches most menu titles comes first, English last. Some titles (View) come from macOS, not from Shapr3D.
    static func load() throws {
        guard tables.isEmpty else { return }
        guard let res = try process().bundleURL?.appendingPathComponent("Contents/Resources"),
              let all = try? FileManager.default.contentsOfDirectory(at: res, includingPropertiesForKeys: nil) else { return }
        let bar = Set(menuBar().compactMap { text($0, kAXTitleAttribute).map(clean) })
        func score(_ t: [String: String]) -> Int {
            ["Menubar.File.title", "Menubar.Edit.title"].filter { t[$0].map { bar.contains(clean($0)) } ?? false }.count
        }
        let en = table(res.appendingPathComponent("en.lproj"))
        var best = ("en", en, score(en))
        for l in all where best.2 < 2 && l.pathExtension == "lproj" && l.lastPathComponent != "en.lproj" {
            let t = table(l), k = score(t)
            if k > best.2 { best = (l.deletingPathExtension().lastPathComponent, t, k) }
        }
        tables = best.0 == "en" ? [("en", en)] : [(best.0, best.1), ("en", en)]
    }
    static func of(_ key: String) -> [String] {
        tables.flatMap { [$0.1[key], $0.1[key + ".Apple"]] }.compactMap { $0 }.map(clean)
    }
    static func matches(_ e: AXUIElement, _ keys: [String]) -> Bool {
        let w = Set(keys.flatMap(of))
        return labels(e).contains { w.contains(clean($0)) }
    }
}

// MARK: - Menus
func menuBar() -> [AXUIElement] { (try? app()).flatMap { attr($0, kAXMenuBarAttribute) }.map { children($0 as! AXUIElement) } ?? [] }
func items(_ e: AXUIElement) -> [AXUIElement] { children(e).flatMap(children) }

/// Undo and redo are also known by their shortcut, in case macOS and not Shapr3D names them.
func isUndoRedo(_ e: AXUIElement, _ key: String) -> Bool {
    guard key == "General.undo" || key == "General.redo", text(e, kAXMenuItemCmdCharAttribute) == "Z" else { return false }
    return (attr(e, kAXMenuItemCmdModifiersAttribute) as? Int) == (key == "General.undo" ? 0 : 1)
}
/// The View menu is named by macOS, so it is recognised by what is in it.
func isViewMenu(_ e: AXUIElement) -> Bool {
    items(e).contains { Words.matches($0, ["Menubar.View.showGrid", "Menubar.View.showItems", "Menubar.View.SortBy.title"]) }
}

func menuItem(_ path: [String], byKey: Bool) throws -> AXUIElement {
    try Words.load()
    var level = menuBar(), hit: AXUIElement?
    for (n, p) in path.enumerated() {
        hit = level.first { byKey ? Words.matches($0, [p]) || isUndoRedo($0, p) : clean(text($0, kAXTitleAttribute) ?? "") == clean(p) }
        if hit == nil && byKey && n == 0 && path.count > 1 {  // a menu title we do not know: take the menu that has the wanted item
            hit = level.first { items($0).contains { Words.matches($0, [path[1]]) || isUndoRedo($0, path[1]) } }
        }
        guard let h = hit else {
            let seen = level.compactMap { text($0, kAXTitleAttribute) }.joined(separator: ", ")
            throw Failure("menu_missing", "menu item \"\(p)\" is not there; available: \(seen)")
        }
        level = items(h)
    }
    return hit!
}

/// Shapr3D disables its menus in the background. Bring it forward only for as long as it takes, then give the focus back.
func pressMenu(_ path: [String], byKey: Bool) throws -> Dict {
    if enabled(try menuItem(path, byKey: byKey)) { try press(try menuItem(path, byKey: byKey)); return ["pressed": path, "brought_forward": false] }
    let before = NSWorkspace.shared.frontmostApplication, ax = try app()
    func giveBack() {
        guard let b = before, b.bundleIdentifier != target else { return }
        AXUIElementSetAttributeValue(AXUIElementCreateApplication(b.processIdentifier), kAXFrontmostAttribute as CFString, kCFBooleanTrue)
        b.activate()
    }
    defer { giveBack() }
    AXUIElementSetAttributeValue(ax, kAXFrontmostAttribute as CFString, kCFBooleanTrue)
    let end = Date().addingTimeInterval(5)
    repeat {
        let e = try menuItem(path, byKey: byKey)
        if enabled(e) {
            try press(e)
            usleep(150_000)  // let the app start the action before it loses the focus again
            return ["pressed": path, "brought_forward": true]
        }
        usleep(60_000)
    } while Date() < end
    throw Failure("menu_disabled", "this menu item is not available right now")
}

// MARK: - Screenshot
func blocking<T>(_ f: @escaping () async throws -> T) throws -> T {
    let s = DispatchSemaphore(value: 0); var v: Result<T, Error>?
    Task.detached { do { v = .success(try await f()) } catch { v = .failure(error) }; s.signal() }
    guard s.wait(timeout: .now() + 20) == .success, let v else { throw Failure("screenshot_failed", "the screenshot did not finish in 20 s") }
    return try v.get()
}
func screenshot(_ path: String) throws -> Dict {
    _ = try process()
    guard CGPreflightScreenCaptureAccess() else { throw Failure("no_screen_recording", "the helper does not have the Screen Recording permission") }
    return try blocking {
        let w = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false).windows
            .filter { $0.owningApplication?.bundleIdentifier == target && $0.frame.width > 200 }
            .max { ($0.isOnScreen ? 1 : 0, $0.frame.width * $0.frame.height) < ($1.isOnScreen ? 1 : 0, $1.frame.width * $1.frame.height) }
        guard let w else { throw Failure("no_window", "no Shapr3D window found") }
        let c = SCStreamConfiguration(), k = min(1.0, 1600 / w.frame.width)
        c.width = Int(w.frame.width * k); c.height = Int(w.frame.height * k); c.showsCursor = false
        let i = try await SCScreenshotManager.captureImage(contentFilter: SCContentFilter(desktopIndependentWindow: w), configuration: c)
        guard let d = NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:]) else { throw Failure("screenshot_failed", "cannot encode the screenshot") }
        try d.write(to: URL(fileURLWithPath: path))
        return ["file": path, "window": w.title ?? "", "width": i.width, "height": i.height]
    }
}

// MARK: - Steps
/// Which dialog is open: save_panel, import_location, import_preferences, other, or nil.
func dialog() throws -> String? {
    if try savePanel() != nil { return "save_panel" }
    let s = try sheets()
    if s.isEmpty { return nil }
    try Words.load()
    if !find(in: s, { id($0) == dialogButtons["import"]!.id }).isEmpty { return "import_preferences" }
    if !find(in: s, { role($0) == kAXButtonRole && Words.matches($0, ["Import.Location.current"]) }).isEmpty { return "import_location" }
    return "other"
}

func run(_ s: Dict) throws -> Any {
    switch s["op"] as? String ?? "" {
    case "status":
        let a = NSRunningApplication.runningApplications(withBundleIdentifier: target).first
        var v: Dict = ["running": a != nil, "accessibility": AXIsProcessTrusted(), "screen_recording": CGPreflightScreenCaptureAccess()]
        if a != nil && AXIsProcessTrusted() {
            try Words.load()
            v["windows"] = try windows().filter { id($0) != "save-panel" }.map { text($0, kAXTitleAttribute) ?? "" }
            v["dialog"] = try dialog() ?? ""
            v["language"] = Words.tables.first?.0 ?? ""
            v["project_open"] = (try? menuItem(["Menubar.File.title", "Menubar.File.exportTo"], byKey: true)) != nil
        }
        return v
    case "request_permissions":
        let ax = AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
        var sc = CGPreflightScreenCaptureAccess()
        if !sc {  // asking and then really trying is what makes macOS list the app
            sc = CGRequestScreenCaptureAccess()
            _ = try? blocking { try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true).windows.count }
            usleep(1_500_000)
        }
        return ["accessibility": ax, "screen_recording": sc]
    case "menu_list":
        let path = s["path"] as? [String] ?? []
        let l = path.isEmpty ? menuBar() : items(try menuItem(path, byKey: false))
        _ = try app()
        return l.compactMap { e in text(e, kAXTitleAttribute).map { ["title": $0, "submenu": !children(e).isEmpty] as Dict } }
    case "menu":
        if let a = s["action"] as? String {
            guard let p = menuActions[a] else { throw Failure("refused", "the helper does not perform \"\(a)\"") }
            return try pressMenu(p, byKey: true)
        }
        let path = s["path"] as? [String] ?? []
        try Words.load()
        guard path.count > 1, isViewMenu(try menuItem([path[0]], byKey: false)) else {
            throw Failure("refused", "only items of the View menu can be pressed by path")
        }
        return try pressMenu(path, byKey: false)
    case "button":
        guard let n = s["name"] as? String, let b = dialogButtons[n] else { throw Failure("refused", "the helper does not press \"\(s["name"] ?? "")\"") }
        try Words.load()
        let sh = try sheets()
        guard let e = find(in: sh, { role($0) == kAXButtonRole && (b.id != nil && id($0) == b.id || Words.matches($0, b.keys)) }).first else {
            throw Failure("button_missing", "the button \"\(n)\" is not visible")
        }
        if n == "ok" && find(in: sh, max: 2, { role($0) == kAXButtonRole }).count != 1 {  // only a plain message may be confirmed
            throw Failure("refused", "this dialog offers a choice, so it is left to the user")
        }
        guard enabled(e) else { throw Failure("button_disabled", "the button \"\(n)\" is disabled") }
        try press(e)
        return ["pressed": n]
    case "save":  // fill in the system save panel and confirm it
        guard let name = s["name"] as? String, let p = try savePanel() else { throw Failure("no_save_panel", "the save panel is not open") }
        guard let f = find(in: [p], { id($0) == "saveAsNameTextField" }).first, let ok = find(in: [p], { id($0) == "OKButton" }).first else {
            throw Failure("save_panel_changed", "the save panel does not look as expected")
        }
        let old = text(f, kAXValueAttribute) ?? ""
        var r = CFRange(location: 0, length: old.utf16.count)
        AXUIElementSetAttributeValue(f, kAXFocusedAttribute as CFString, kCFBooleanTrue)
        AXUIElementSetAttributeValue(f, kAXSelectedTextRangeAttribute as CFString, AXValueCreate(.cfRange, &r)!)
        AXUIElementSetAttributeValue(f, kAXSelectedTextAttribute as CFString, name as CFString)
        if text(f, kAXValueAttribute) != name { AXUIElementSetAttributeValue(f, kAXValueAttribute as CFString, name as CFString) }
        guard let now = text(f, kAXValueAttribute), now.hasPrefix(name) else { throw Failure("save_name_failed", "the file name could not be filled in") }
        let folder = find(in: [p], { role($0) == kAXPopUpButtonRole }).first.flatMap { text($0, kAXValueAttribute) } ?? ""
        try press(ok)
        return ["name": now, "folder": folder]
    case "cancel_save":
        if let p = try savePanel(), let c = find(in: [p], { id($0) == "CancelButton" }).first { try press(c) }
        return [:] as Dict
    case "wait_dialog":  // returns the kind of dialog that appeared, or "" after the timeout; gone: true waits until none is open
        let end = Date().addingTimeInterval(s["timeout"] as? Double ?? 10), gone = s["gone"] as? Bool ?? false
        repeat {
            let d = try dialog()
            if (d == nil) == gone { return ["dialog": d ?? ""] }
            usleep(200_000)
        } while Date() < end
        return ["dialog": gone ? (try dialog() ?? "") : ""]
    case "dialog_text":
        let sh = try sheets()
        let buttons = find(in: sh, max: 20) { role($0) == kAXButtonRole }.flatMap { labels($0).prefix(1) }
        return ["text": find(in: sh, max: 60) { role($0) == kAXStaticTextRole }.flatMap { labels($0).prefix(1) }, "buttons": buttons]
    case "labels":
        return find(in: try windows().filter { id($0) != "save-panel" }, max: s["max"] as? Int ?? 800) { !labels($0).isEmpty }.flatMap(labels)
    case "screenshot":
        return try screenshot(s["path"] as? String ?? "")
    default:
        throw Failure("refused", "unknown step \(s["op"] ?? "")")
    }
}

_ = NSApplication.shared
let args = CommandLine.arguments
guard let i = args.firstIndex(of: "--in"), let o = args.firstIndex(of: "--out"), args.count > max(i, o) + 1 else {
    print("Helper of shapr3d-bridge. The MCP server starts it; it does nothing on its own."); exit(2)
}
var result: Dict = [:], done: [Any] = []
do {
    let steps = try JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: args[i + 1]))) as? [Dict] ?? []
    for s in steps { done.append(try run(s)) }
} catch let e as Failure { result["error"] = e.text; result["code"] = e.code } catch { result["error"] = error.localizedDescription; result["code"] = "error" }
result["steps"] = done
try JSONSerialization.data(withJSONObject: result).write(to: URL(fileURLWithPath: args[o + 1]), options: .atomic)
