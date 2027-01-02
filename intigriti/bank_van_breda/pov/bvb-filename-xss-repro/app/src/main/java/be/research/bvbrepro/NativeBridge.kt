// Research reproduction of the Bank Van Breda / Bank J. Van Breda mobile client's
// JsBridge, for the triager-requested PoC on report BANKVANBREDA-2DR5X96O.
//
// Source: BVB.EOS.OnlineBanking.UI.Mobile.Droid.Handlers.Helpers/JsBridge.cs
//   - interface name bound by CustomWebViewHandler.cs:42
//        webView.AddJavascriptInterface(new JsBridge(this), "jsBridge");
//   - exposed method JsBridge.cs:20-22
//        [Export("invokeAction")]
//        [JavascriptInterface]
//        public void InvokeAction(string data)
//
// Both decorations in the real code — `[Export(...)]` for Xamarin.Android JNI and
// `[JavascriptInterface]` for Android WebView — are what make the method
// callable from JS. The Kotlin equivalent is a single `@JavascriptInterface`
// annotation on a method of a class that gets handed to `addJavascriptInterface`.

package be.research.bvbrepro

import android.util.Log
import android.webkit.JavascriptInterface

/**
 * Reproduction of `BVB.EOS.OnlineBanking.UI.Mobile.Droid.Handlers.Helpers.JsBridge`.
 *
 * Bound by [BvbWebViewConfig.apply] with the interface name `"jsBridge"` — matching
 * `CustomWebViewHandler.cs:42`. The real JsBridge forwards the data string into a
 * MAUI `ICommand`; we only need to observe the reach from JS → native, so we log
 * to Logcat under tag `BVB-REPRO-BRIDGE`. A filename payload that triggers
 * `invokeCSCode('…')` (which routes through the page shim to `jsBridge.invokeAction`)
 * proves JS → native reach by producing a Logcat line with the payload data.
 */
class NativeBridge(private val onInvoke: (String) -> Unit) {

    /**
     * The one exposed method. Named exactly `invokeAction`, matching
     * `[Export("invokeAction")]` + `[JavascriptInterface]` in `JsBridge.cs:20-21`.
     *
     * In the real app the signature is `public void InvokeAction(string data)`;
     * Java/Kotlin method names on `@JavascriptInterface` methods are what JS
     * sees, so this method is named `invokeAction` (lowercase 'i') to match the
     * Export attribute, not the C# PascalCase method name.
     */
    @JavascriptInterface
    fun invokeAction(data: String) {
        Log.i(TAG, "jsBridge.invokeAction called from JS: $data")
        onInvoke(data)
    }

    companion object {
        const val TAG = "BVB-REPRO-BRIDGE"
    }
}
