import Foundation
import Capacitor
import WidgetKit

/// Gibt das heutige (und morgige) Outfit aus der Web-App an das Widget weiter.
/// Ablage im gemeinsamen App-Group-Ordner: outfit.json + outfit-0.png / outfit-1.png.
@objc(TragfrohWidgetPlugin)
public class TragfrohWidgetPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "TragfrohWidgetPlugin"
    public let jsName = "TragfrohWidget"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "update", returnType: CAPPluginReturnPromise)
    ]

    static let appGroup = "group.de.tragfroh.app"

    @objc func update(_ call: CAPPluginCall) {
        guard let dir = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: Self.appGroup) else {
            // Ohne App Group (z. B. kostenloses Apple-Konto beim Testen) gibt es kein Widget.
            call.reject("Kein gemeinsamer Speicher für das Widget")
            return
        }
        let days = call.getArray("days", JSObject.self) ?? []
        var out: [[String: Any]] = []
        for (i, day) in days.prefix(2).enumerated() {
            let items = (day["items"] as? JSArray ?? []).compactMap { $0 as? String }
            var entry: [String: Any] = [
                "date": day["date"] as? String ?? "",
                "title": day["title"] as? String ?? "",
                "items": items,
                "weather": day["weather"] as? String ?? ""
            ]
            let file = dir.appendingPathComponent("outfit-\(i).png")
            if let b64 = day["image"] as? String, !b64.isEmpty, let data = Data(base64Encoded: b64) {
                try? data.write(to: file, options: .atomic)
                entry["image"] = file.lastPathComponent
            } else {
                try? FileManager.default.removeItem(at: file)
            }
            out.append(entry)
        }
        do {
            let json = try JSONSerialization.data(withJSONObject: ["days": out])
            try json.write(to: dir.appendingPathComponent("outfit.json"), options: .atomic)
        } catch {
            call.reject("Widget-Daten konnten nicht gespeichert werden")
            return
        }
        WidgetCenter.shared.reloadAllTimelines()
        call.resolve()
    }
}
