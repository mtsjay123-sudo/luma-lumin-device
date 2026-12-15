// Luma on an Android phone: a window onto the Luma at home. Not built or run yet (see apps/README.md).
package tech.lumin.luma

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.net.http.SslError
import android.os.Bundle
import android.text.InputType
import android.webkit.SslErrorHandler
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import java.security.MessageDigest

private const val FIRST_ADDRESS = "https://luma.local:8096/"

class MainActivity : Activity() {
    private lateinit var web: WebView
    private val kept by lazy { getSharedPreferences("luma", MODE_PRIVATE) }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.settings.javaScriptEnabled = true          // the lamp's own phone page needs it; nothing but the lamp is ever loaded
        web.settings.domStorageEnabled = true
        web.webViewClient = object : WebViewClient() {
            // Only the lamp. A link anywhere else is opened in the phone's browser, never inside this window.
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val home = Uri.parse(address()).host
                if (request.url.scheme == "https" && request.url.host == home) return false
                if (request.url.scheme == "https" || request.url.scheme == "http") startActivity(Intent(Intent.ACTION_VIEW, request.url))
                return true
            }

            // The lamp's certificate is its own. The first one seen is remembered; after that only the same one is trusted.
            override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
                val home = Uri.parse(address()).host
                val cert = error.certificate?.x509Certificate
                if (cert == null || Uri.parse(error.url).host != home) return handler.cancel()
                val seen = MessageDigest.getInstance("SHA-256").digest(cert.encoded).joinToString("") { "%02x".format(it) }
                val before = kept.getString("certificate", null)
                if (before == null) kept.edit().putString("certificate", seen).apply()
                if (before == null || before == seen) handler.proceed() else {
                    handler.cancel()
                    ask("This isn't the Luma this phone met before. If you set your Luma up again, forget it here and connect again.")
                }
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) ask("Can't reach your Luma right now. Is this phone on your home Wi-Fi?")
            }
        }
        web.setOnLongClickListener { false }
        setContentView(web)
        web.loadUrl(address())
    }

    private fun address() = kept.getString("address", FIRST_ADDRESS) ?: FIRST_ADDRESS

    private fun ask(why: String) {
        val box = EditText(this).apply { setText(address()); inputType = InputType.TYPE_TEXT_VARIATION_URI }
        AlertDialog.Builder(this).setTitle("Luma").setMessage(why).setView(box)
            .setPositiveButton("Connect") { _, _ ->
                val said = box.text.toString().trim()
                if (said.startsWith("https://") && Uri.parse(said).host != null) kept.edit().putString("address", said).apply()
                web.loadUrl(address())
            }
            .setNeutralButton("Forget this Luma") { _, _ ->
                kept.edit().remove("certificate").remove("address").apply()
                web.loadUrl(address())
            }
            .setNegativeButton("Close", null).show()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }
}
