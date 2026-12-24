import UIKit
import Capacitor

/// Eigener Bridge-Controller, damit app-eigene Plugins (ohne npm-Paket) registriert werden.
class MainViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(TragfrohWidgetPlugin())
    }
}
