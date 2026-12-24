#!/usr/bin/env bash
# Rauchtest im Emulator (siehe .github/workflows/android-test.yml): installieren, starten, Fotos, Zurück-Taste.
set -u
APK="$1"; OUT="$2"; PKG=de.tragfroh.app
mkdir -p "$OUT"
shot() { adb exec-out screencap -p > "$OUT/$1.png"; echo "Bild: $1"; }
adb install -r "$APK" || exit 1
adb logcat -c
adb shell am start -W -n $PKG/.MainActivity
sleep 30; shot 1-start
# Einführung: "Für mich" bzw. erster Knopf unten mittig antippen ist geräteabhängig, daher nur Fotos + Logs
adb shell input keyevent 4; sleep 3; shot 2-nach-zurueck
adb shell am start -n $PKG/.MainActivity; sleep 5; shot 3-wieder-offen
adb shell cmd uimode night yes; sleep 3; adb shell am force-stop $PKG; adb shell am start -W -n $PKG/.MainActivity; sleep 20; shot 4-dunkel
echo "----- Konsole der App -----"
adb logcat -d -s Capacitor/Console:* Capacitor:E chromium:E | tail -80
echo "----- Abstürze -----"
if adb logcat -d -b crash | grep -q "$PKG"; then adb logcat -d -b crash | tail -60; echo "ABSTURZ gefunden"; exit 1; fi
if adb logcat -d -s Capacitor/Console:E | grep -q "E Capacitor/Console"; then echo "JS-Fehler gefunden"; exit 1; fi
pidof_app=$(adb shell pidof $PKG); [ -n "$pidof_app" ] || { echo "App läuft nicht mehr"; exit 1; }
echo "Rauchtest ok"
