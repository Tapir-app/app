# Tragfroh als iPhone- und Android-App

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
- Nach jeder Änderung an der Web-App: `npm run ios` bzw. `npm run android` erneut ausführen.
- Die Ordner `www/` und `node_modules/` werden erzeugt und gehören nicht ins Repo.

# Android

Dieselbe Hülle, Ordner `android/`. Eine Domain braucht die Android-App nicht: die Web-App steckt fertig in der App
(auch die Foto-Erkennung), Erinnerungen kommen als Android-Mitteilungen, Zurück-Taste und Kamera funktionieren wie gewohnt.

## Ohne eigenen Computer: GitHub baut die App

Bei jeder Änderung an `native/` (auf `main`, `naechstes-update` oder in einem Pull Request) baut GitHub die App
(Workflow „Android-App bauen“). Im Lauf unten unter **Artifacts**:

- **tragfroh-test-apk**: Testversion zum direkten Installieren. ZIP auf dem Android-Handy öffnen, `app-debug.apk`
  antippen, „Aus dieser Quelle installieren“ erlauben. Neue Testversionen installieren sich darüber.
  Meldet Android „App nicht installiert“, wurde der Testschlüssel neu erzeugt (passiert nach ein paar Wochen ohne Bau):
  dann vorher Sicherung speichern, alte Version löschen, neu installieren.
- **tragfroh-play-aab**: die Datei für Google Play. Entsteht nur, wenn der Upload-Schlüssel eingetragen ist (unten).

## Upload-Schlüssel für Google Play (einmalig)

Google Play verlangt, dass jede Store-Datei mit demselben Schlüssel unterschrieben ist. Der Schlüssel gehört **nicht** ins Repo.

1. Auf dem Mac im Terminal (Java ist mit Android Studio dabei, sonst `brew install openjdk`):
   ```
   keytool -genkeypair -v -keystore ~/tragfroh-upload.jks -alias upload -keyalg RSA -keysize 4096 -validity 10000
   base64 -i ~/tragfroh-upload.jks | pbcopy
   ```
   Passwort gut aufheben (Passwort-Manager) und die Datei `tragfroh-upload.jks` sichern.
2. Auf GitHub: Repo → **Settings → Secrets and variables → Actions → New repository secret**, vier Einträge:
   `ANDROID_KEYSTORE_BASE64` (aus der Zwischenablage), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (= `upload`),
   `ANDROID_KEY_PASSWORD` (dasselbe Passwort, wenn keytool nicht extra fragt).
3. In der Play Console beim ersten Hochladen „Play App Signing“ annehmen. Google hält dann den eigentlichen
   App-Schlüssel; geht der Upload-Schlüssel verloren, kann man ihn dort ersetzen lassen.

## Auf dem Mac selbst bauen (optional)

Android Studio installieren (kostenlos), dann:
```
cd app/native
npm install
npm run android
```
Android Studio öffnet sich; ein Android-Handy mit USB-Debugging anschließen oder einen Emulator wählen und ▶ drücken.

## Version

`versionName` und `versionCode` kommen aus `APP_VERSION` in `index.html` (0.58 → 58, 1.2 → 1002).
Google Play nimmt jede Nummer nur einmal: vor jedem Hochladen die Version erhöhen.
