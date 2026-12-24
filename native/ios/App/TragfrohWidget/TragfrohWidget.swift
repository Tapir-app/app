import WidgetKit
import SwiftUI
import UIKit

// Widget „Heutiges Outfit“: zeigt, was die App für heute (ab Mitternacht: morgen) geplant hat.
// Die App legt die Daten im gemeinsamen App-Group-Ordner ab (siehe App/TragfrohWidgetPlugin.swift).

private let appGroup = "group.de.tragfroh.app"

struct OutfitDay: Decodable {
    let date: String
    let title: String
    let items: [String]
    let weather: String
    let image: String?
}

private struct OutfitFile: Decodable {
    let days: [OutfitDay]
}

struct OutfitEntry: TimelineEntry {
    let date: Date
    let day: OutfitDay?
    let image: UIImage?
}

private enum Store {
    static var dir: URL? { FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroup) }

    static func days() -> [OutfitDay] {
        guard let dir, let data = try? Data(contentsOf: dir.appendingPathComponent("outfit.json")),
              let file = try? JSONDecoder().decode(OutfitFile.self, from: data) else { return [] }
        return file.days
    }

    static func image(_ name: String?) -> UIImage? {
        guard let name, let dir else { return nil }
        return UIImage(contentsOfFile: dir.appendingPathComponent(name).path)
    }

    static func startOfDay(_ iso: String) -> Date? {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = .current
        f.dateFormat = "yyyy-MM-dd"
        return f.date(from: iso).map { Calendar.current.startOfDay(for: $0) }
    }
}

struct Provider: TimelineProvider {
    func placeholder(in context: Context) -> OutfitEntry {
        OutfitEntry(date: Date(), day: OutfitDay(date: "", title: "Heute", items: ["Weiße Bluse", "Dunkle Jeans", "Weiße Sneaker"], weather: "12° / 6°", image: nil), image: nil)
    }

    func getSnapshot(in context: Context, completion: @escaping (OutfitEntry) -> Void) {
        let entries = makeEntries()
        completion(entries.first(where: { $0.day != nil }) ?? (context.isPreview ? placeholder(in: context) : entries[0]))
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<OutfitEntry>) -> Void) {
        completion(Timeline(entries: makeEntries(), policy: .atEnd))
    }

    /// Ein Eintrag pro geplantem Tag (heute jetzt, morgen ab Mitternacht), danach ein leerer Eintrag.
    private func makeEntries() -> [OutfitEntry] {
        let now = Date(), cal = Calendar.current, today = cal.startOfDay(for: now)
        var entries: [OutfitEntry] = []
        var last = today
        for day in Store.days() {
            guard let start = Store.startOfDay(day.date), start >= today else { continue }
            entries.append(OutfitEntry(date: max(start, now), day: day, image: Store.image(day.image)))
            last = start
        }
        let end = cal.date(byAdding: .day, value: 1, to: last) ?? now.addingTimeInterval(86_400)
        if entries.isEmpty || entries[0].date > now { entries.insert(OutfitEntry(date: now, day: nil, image: nil), at: 0) }
        entries.append(OutfitEntry(date: max(end, now), day: nil, image: nil))
        return entries
    }
}

// MARK: - Farben (wie die App, Palette Bordeaux)

private extension Color {
    static let tfAccent = Color(red: 0x6d / 255, green: 0x1f / 255, blue: 0x2f / 255)
    static let tfBackground = Color(UIColor { $0.userInterfaceStyle == .dark
        ? UIColor(red: 0.10, green: 0.09, blue: 0.09, alpha: 1)
        : UIColor(red: 0xf8 / 255, green: 0xf1 / 255, blue: 0xf0 / 255, alpha: 1) })
    static let tfCard = Color(UIColor { $0.userInterfaceStyle == .dark
        ? UIColor(red: 0.16, green: 0.15, blue: 0.15, alpha: 1)
        : UIColor.white })
}

// MARK: - Ansichten

struct OutfitWidgetView: View {
    @Environment(\.widgetFamily) var family
    let entry: OutfitEntry

    var body: some View {
        switch family {
        case .accessoryRectangular: lockScreen
        case .systemSmall: small
        default: medium
        }
    }

    private var title: String { entry.day?.title ?? "Heute" }

    @ViewBuilder private var figure: some View {
        if let image = entry.image {
            Image(uiImage: image).resizable().scaledToFit()
        } else {
            Image(systemName: "tshirt").font(.system(size: 34, weight: .light)).foregroundStyle(Color.tfAccent.opacity(0.6))
        }
    }

    private var empty: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("Noch kein Outfit").font(.system(size: 15, weight: .semibold))
            Text("Tippe hier und plane in Tragfroh, was du heute anziehst.").font(.system(size: 12)).foregroundStyle(.secondary)
        }
    }

    private var header: some View {
        HStack(spacing: 6) {
            Text(title.uppercased()).font(.system(size: 11, weight: .bold)).foregroundStyle(Color.tfAccent)
            if let w = entry.day?.weather, !w.isEmpty {
                Text(w).font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary).lineLimit(1)
            }
        }
    }

    private var small: some View {
        VStack(alignment: .leading, spacing: 4) {
            header
            if entry.day?.items.isEmpty ?? true {
                Spacer(minLength: 0)
                empty
            } else if entry.image != nil {
                figure.frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                list(max: 4)
                Spacer(minLength: 0)
            }
        }
        .containerBackground(for: .widget) { Color.tfBackground }
    }

    private var medium: some View {
        HStack(spacing: 12) {
            if !(entry.day?.items.isEmpty ?? true) {
                figure
                    .padding(6)
                    .frame(width: 96)
                    .frame(maxHeight: .infinity)
                    .background(Color.tfCard, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            }
            VStack(alignment: .leading, spacing: 6) {
                header
                if entry.day?.items.isEmpty ?? true { empty } else { list(max: 5) }
                Spacer(minLength: 0)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .containerBackground(for: .widget) { Color.tfBackground }
    }

    private func list(max: Int) -> some View {
        let items = entry.day?.items ?? []
        return VStack(alignment: .leading, spacing: 3) {
            ForEach(Array(items.prefix(max).enumerated()), id: \.offset) { _, name in
                Text(name).font(.system(size: 13, weight: .medium)).lineLimit(1)
            }
            if items.count > max {
                Text("+ \(items.count - max) weitere").font(.system(size: 12)).foregroundStyle(.secondary)
            }
        }
    }

    private var lockScreen: some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(title).font(.system(size: 13, weight: .bold))
            if let items = entry.day?.items, !items.isEmpty {
                Text(items.joined(separator: ", ")).font(.system(size: 12)).lineLimit(2)
            } else {
                Text("Noch kein Outfit geplant").font(.system(size: 12))
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .containerBackground(for: .widget) { Color.clear }
    }
}

// MARK: - Widget

struct TodayOutfitWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "HeutigesOutfit", provider: Provider()) { entry in
            OutfitWidgetView(entry: entry)
        }
        .configurationDisplayName("Heutiges Outfit")
        .description("Zeigt, was du heute anziehen willst.")
        .supportedFamilies([.systemSmall, .systemMedium, .accessoryRectangular])
    }
}

@main
struct TragfrohWidgetBundle: WidgetBundle {
    var body: some Widget {
        TodayOutfitWidget()
    }
}
