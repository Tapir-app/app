# Tragfroh als iPhone-App

Die iPhone-App ist eine Hülle (Capacitor 9) um dieselbe Web-App. Dazu kommen echte iPhone-Funktionen:
Erinnerungen als Mitteilungen (statt Kalenderdatei), Sicherung/Listen/Bilder über das Teilen-Menü,
Foto-Erkennung fest eingebaut (kein Download) und ein Widget „Heutiges Outfit“ für Home- und Sperrbildschirm.

## Einmalig auf dem Mac einrichten

1. **Xcode** aus dem Mac App Store laden (kostenlos, groß). Xcode 27 braucht macOS Tahoe 26.6 oder neuer.
   Xcode einmal öffnen und die iOS-Plattform installieren, wenn es fragt.
2. **Node.js 24 (LTS)** von https://nodejs.org installieren.
3. Terminal öffnen und den Code holen:
   ```
   git clone https://github.com/Tapir-app/app.git
   cd app/native
   npm install
   ```

## App bauen und auf dem iPhone starten

```
cd app/native
npm run ios
```

Das baut die Web-App, kopiert sie ins iPhone-Projekt und öffnet Xcode. In Xcode:

1. Links auf **App** klicken → Reiter **Signing & Capabilities** → bei **Team** deine Apple-ID wählen
   (über „Add an Account…“). Ohne bezahltes Konto läuft die App 7 Tage auf deinem eigenen iPhone.
   Dasselbe Team auch beim Ziel **TragfrohWidget** wählen.
2. iPhone per Kabel anschließen. Auf dem iPhone: Einstellungen → Datenschutz & Sicherheit →
   **Entwicklermodus** einschalten (Neustart).
3. Oben in Xcode dein iPhone als Ziel wählen und auf ▶ (Run) klicken.

## Widget „Heutiges Outfit“

- Ziel `TragfrohWidget` (WidgetKit, ab iOS 17): klein, mittel und Sperrbildschirm.
- Die App gibt heute und morgen (Bild der Figur, Teile, Wetter) über das Plugin
  `App/TragfrohWidgetPlugin.swift` in den gemeinsamen Ordner `group.de.tragfroh.app`.
  Ab Mitternacht zeigt das Widget automatisch „Morgen“ als neuen Tag.
- Die App Group steht nur in der **Release**-Einstellung (Archive/TestFlight), weil kostenlose
  Apple-Konten keine App Groups dürfen. Beim kostenlosen Test zeigt das Widget daher „Noch kein Outfit“.
  Mit bezahltem Konto: unter Signing & Capabilities bei App und TragfrohWidget **App Groups** →
  `group.de.tragfroh.app` auch für Debug setzen, dann zeigt es schon beim Testen das Outfit.

## Später: in den App Store

Mit dem Apple Developer Program (99 €/Jahr): in Xcode **Product → Archive**, dann
**Distribute App → App Store Connect**. Danach erst TestFlight (Testen mit Freunden), dann Prüfung.

## Wichtig

- App-ID: `de.tragfroh.app`. Nicht mehr ändern, sobald die App im Store ist.
- Nach jeder Änderung an der Web-App: `npm run ios` erneut ausführen.
- Die Ordner `www/` und `node_modules/` werden erzeugt und gehören nicht ins Repo.
