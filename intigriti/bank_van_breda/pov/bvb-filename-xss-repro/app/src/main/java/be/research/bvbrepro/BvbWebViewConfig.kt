// Research reproduction of the Bank Van Breda / Bank J. Van Breda mobile client's
// CustomWebViewHandler.CreatePlatformView(), for the triager-requested PoC on
// report BANKVANBREDA-2DR5X96O.
//
// Source: BVB.EOS.OnlineBanking.UI.Mobile.Handlers/CustomWebViewHandler.cs
//   CreatePlatformView() body, lines 35-44.
//
// Every setting below cites its exact source line so the triager (or the bank's
// own engineers) can confirm the reproduction uses the same flags as the real
// Conversations WebView instance.

package be.research.bvbrepro

import android.annotation.SuppressLint
import android.webkit.WebView

/**
 * Applies the exact Android `WebSettings` + `addJavascriptInterface` binding
 * that `CustomWebViewHandler.CreatePlatformView()` applies in the real app.
 *
 * All five lines below trace to `CustomWebViewHandler.cs`; see
 * `pov/EXTRACTED-webview-config.md` for the file:line table.
 *
 * The `@SuppressLint("SetJavaScriptEnabled")` and
 * `@SuppressLint("JavascriptInterface")` annotations document that the
 * reproduction is **intentionally** enabling the same lint-flagged features
 * the real app enables. Android Studio surfaces these as warnings precisely
 * because they expand the attack surface — which is the whole point of
 * reproducing the original configuration faithfully.
 */
object BvbWebViewConfig {

    @SuppressLint("SetJavaScriptEnabled", "JavascriptInterface")
    fun apply(webView: WebView, bridge: NativeBridge) {
        // CustomWebViewHandler.cs:36
        webView.settings.javaScriptEnabled = true

        // CustomWebViewHandler.cs:37
        webView.settings.allowFileAccess = true

        // CustomWebViewHandler.cs:38
        // (Deprecated in Android API 30+ but still honoured; the real app targets
        //  pre-30 behaviour for this setting.)
        @Suppress("DEPRECATION")
        webView.settings.allowFileAccessFromFileURLs = true

        // CustomWebViewHandler.cs:39
        @Suppress("DEPRECATION")
        webView.settings.allowUniversalAccessFromFileURLs = true

        // CustomWebViewHandler.cs:40-41 are cosmetic (VerticalScrollBarEnabled=false,
        // TextZoom=100) — skipped; they do not affect the sink.

        // CustomWebViewHandler.cs:42
        // Interface name MUST be "jsBridge" (case-sensitive) — the inline page
        // shim at HTMLHelper.cs:110 calls `jsBridge.invokeAction(data)`.
        webView.addJavascriptInterface(bridge, "jsBridge")

        // CustomWebViewHandler.cs:43 sets a custom WebViewClient
        // (InternalWebViewClient). The real one overrides OnReceivedSslError to
        // call handler.Proceed() unconditionally — see EXTRACTED-webview-config.md §4.
        // We don't need a WebViewClient for the sink demo (no network loads
        // happen; everything is loadDataWithBaseURL("file:///android_asset/", …)),
        // so we omit it.
    }
}
