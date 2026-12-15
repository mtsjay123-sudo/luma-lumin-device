// The one screen: the lamp's own phone page in a web view, talking only to the lamp whose certificate it first saw.
// Not built or run yet (see apps/README.md).
import CryptoKit
import SwiftUI
import WebKit

private let firstAddress = "https://luma.local:8096/"
private let addressKey = "luma.address"
private let pinKey = "luma.certificate"

struct LumaView: View {
    @AppStorage(addressKey) private var address = firstAddress
    @State private var typed = ""
    @State private var showingSettings = false
    @State private var trouble: String?
    @State private var reload = 0

    var body: some View {
        ZStack(alignment: .bottomTrailing) {
            LumaWeb(address: address, reload: reload, trouble: $trouble).ignoresSafeArea(edges: .bottom)
            if let trouble {
                VStack(spacing: 12) {
                    Text(trouble).multilineTextAlignment(.center).padding(.horizontal, 24)
                    Button("Try again") { self.trouble = nil; reload += 1 }
                    Button("Change the address") { typed = address; showingSettings = true }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity).background(Color(.systemBackground))
            }
            Button { typed = address; showingSettings = true } label: {
                Image(systemName: "gearshape").padding(10).background(.thinMaterial, in: Circle())
            }
            .accessibilityLabel("Your Luma's address").padding(12)
        }
        .sheet(isPresented: $showingSettings) {
            NavigationStack {
                Form {
                    Section("Your Luma's address") {
                        TextField(firstAddress, text: $typed).textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
                        Text("On your home Wi-Fi it's usually \(firstAddress). A pairing link from the computer app works here too.")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                    Section {
                        Button("Forget this Luma", role: .destructive) {
                            UserDefaults.standard.removeObject(forKey: pinKey)
                            address = firstAddress; trouble = nil; reload += 1; showingSettings = false
                        }
                    }
                }
                .navigationTitle("Luma").navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Done") {
                            let said = typed.trimmingCharacters(in: .whitespacesAndNewlines)
                            if let url = URL(string: said), url.scheme == "https", url.host != nil { address = said; trouble = nil; reload += 1 }
                            showingSettings = false
                        }
                    }
                }
            }
        }
    }
}

struct LumaWeb: UIViewRepresentable {
    let address: String
    let reload: Int
    @Binding var trouble: String?

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIView(context: Context) -> WKWebView {
        let view = WKWebView(frame: .zero, configuration: WKWebViewConfiguration())
        view.navigationDelegate = context.coordinator
        view.allowsBackForwardNavigationGestures = false
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {
        let wanted = "\(address)#\(reload)"
        guard context.coordinator.shown != wanted, let url = URL(string: address), url.scheme == "https" else { return }
        context.coordinator.shown = wanted
        context.coordinator.home = url.host
        view.load(URLRequest(url: url))
    }

    final class Coordinator: NSObject, WKNavigationDelegate {
        let parent: LumaWeb
        var shown = ""
        var home: String?
        init(_ parent: LumaWeb) { self.parent = parent }

        // Only the lamp. A link anywhere else is opened in Safari, never inside this window.
        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let url = action.request.url else { return decisionHandler(.cancel) }
            if url.scheme == "https", url.host == home { return decisionHandler(.allow) }
            if url.scheme == "about" { return decisionHandler(.allow) }
            if url.scheme == "https" || url.scheme == "http" { UIApplication.shared.open(url) }
            decisionHandler(.cancel)
        }

        // The lamp's certificate is its own. The first one seen is remembered; after that only the same one is trusted.
        func webView(_ webView: WKWebView, didReceive challenge: URLAuthenticationChallenge,
                     completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
            guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
                  challenge.protectionSpace.host == home,
                  let trust = challenge.protectionSpace.serverTrust,
                  let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate], let leaf = chain.first else {
                return completionHandler(.cancelAuthenticationChallenge, nil)
            }
            let seen = SHA256.hash(data: SecCertificateCopyData(leaf) as Data).map { String(format: "%02x", $0) }.joined()
            let kept = UserDefaults.standard.string(forKey: pinKey)
            if kept == nil { UserDefaults.standard.set(seen, forKey: pinKey) }
            if kept == nil || kept == seen { return completionHandler(.useCredential, URLCredential(trust: trust)) }
            DispatchQueue.main.async {
                self.parent.trouble = "This isn't the Luma this phone met before. If you set your Luma up again, choose Forget this Luma and connect again."
            }
            completionHandler(.cancelAuthenticationChallenge, nil)
        }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            if (error as NSError).code == NSURLErrorCancelled { return }
            DispatchQueue.main.async {
                if self.parent.trouble == nil { self.parent.trouble = "Can't reach your Luma right now. Is this phone on your home Wi-Fi?" }
            }
        }
    }
}
