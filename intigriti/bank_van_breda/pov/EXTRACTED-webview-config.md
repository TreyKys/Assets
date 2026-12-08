# Part A — Extracted WebView config + native-bridge definition

Independent re-verification, from the Track-A2 decompiled C# tree at
`~/bvb_apks/bvb_decompiled_cs/`, of the exact WebView settings and JavaScript-bridge
wiring the bank's mobile app uses to render the Conversations detail view. Every
value in the Kotlin reproduction (`app/src/main/java/be/research/bvbrepro/`) ports
from a specific line listed below. Any value not re-verified here is marked and
annotated in `app/src/main/java/be/research/bvbrepro/BvbWebViewConfig.kt`.

The three files that matter are co-located under
`BVB.EOS.OnlineBanking.UI.Mobile.Droid.Handlers.Helpers/` (the Android-platform-
specific handler helpers) and `BVB.EOS.OnlineBanking.UI.Mobile.Handlers/` (the
MAUI-cross-platform handler). Both DLLs were extracted by the Track A2 XABA-v2
pipeline (`vm-results/02-deep-mobile-analysis.md`).

---

## 1. The WebView settings — `CustomWebViewHandler.cs`

`BVB.EOS.OnlineBanking.UI.Mobile.Handlers/CustomWebViewHandler.cs`,
method `CreatePlatformView()`:

```
35:  Android.Webkit.WebView webView = new Android.Webkit.WebView(base.Context);
36:  webView.Settings.JavaScriptEnabled = true;
37:  webView.Settings.AllowFileAccess = true;
38:  webView.Settings.AllowFileAccessFromFileURLs = true;
39:  webView.Settings.AllowUniversalAccessFromFileURLs = true;
40:  webView.VerticalScrollBarEnabled = false;
41:  webView.Settings.TextZoom = 100;
42:  webView.AddJavascriptInterface(new JsBridge(this), "jsBridge");
43:  webView.SetWebViewClient(new InternalWebViewClient());
44:  return webView;
```

| Setting | Value | Source | Used by Kotlin repro? |
|---|---|---|---|
| `JavaScriptEnabled` | `true` | `CustomWebViewHandler.cs:36` | yes — enables the sink |
| `AllowFileAccess` | `true` | `CustomWebViewHandler.cs:37` | yes — needed for `loadDataWithBaseURL("file:///android_asset/", …)` |
| `AllowFileAccessFromFileURLs` | `true` | `CustomWebViewHandler.cs:38` | yes — matches the real app |
| `AllowUniversalAccessFromFileURLs` | `true` | `CustomWebViewHandler.cs:39` | yes — matches the real app |
| `VerticalScrollBarEnabled` | `false` | `CustomWebViewHandler.cs:40` | cosmetic only, skipped |
| `TextZoom` | `100` | `CustomWebViewHandler.cs:41` | cosmetic only, skipped |
| `AddJavascriptInterface(JsBridge, "jsBridge")` | bridge **named `jsBridge`** | `CustomWebViewHandler.cs:42` | yes — exact name preserved in `BvbWebViewConfig.kt` |
| `SetWebViewClient(InternalWebViewClient)` | custom client (see §4) | `CustomWebViewHandler.cs:43` | yes — mirrored to the extent needed for the sink demo |

The config is applied unconditionally at platform-view creation time — every
Conversations WebView instance in the app runs with exactly these flags.

---

## 2. The JS→native bridge — `JsBridge.cs`

`BVB.EOS.OnlineBanking.UI.Mobile.Droid.Handlers.Helpers/JsBridge.cs`:

```
11:  public class JsBridge : Java.Lang.Object
12:  {
13:      private readonly WeakReference<IWebViewHandler> a;
14:
15:      internal JsBridge(IWebViewHandler A_0)
16:      {
17:          a = new WeakReference<IWebViewHandler>(A_0);
18:      }
19:
20:      [Export("invokeAction")]
21:      [JavascriptInterface]
22:      public void InvokeAction(string data)
23:      {
24:          …
         }
```

**One exposed method**: `invokeAction(data: string)`, decorated with both
`[Export("invokeAction")]` (for Xamarin.Android's JNI export) and
`[JavascriptInterface]` (for Android WebView injection). Combined with the
`AddJavascriptInterface(…, "jsBridge")` binding above, this means the JS world
reaches native code via **`jsBridge.invokeAction("…")`**.

Nothing else is exported from `JsBridge` — `InvokeAction` is the single surface.

The native implementation (lines 23-120) forwards the string into
`webView.InteractCommand.Execute(data)` — a `Microsoft.Maui.Controls.Command`
bound by the Communication page view-models. The command dispatches by prefix
(`att#<GUID>`, `doc#<GUID>`, `documentPackage#<GUID>`, cf. the href strings in
`HTMLHelper.cs:904,1219,1474` which were catalogued in the Track B sweep).

---

## 3. The on-page `invokeCSCode` shim — `HTMLHelper.cs`

The sink's `href` calls `invokeCSCode('att#…')`, not `jsBridge.invokeAction`
directly. That function is defined inline in the HTML document itself via the
page-prefix constant:

`BVB.EOS.OnlineBanking.UI.Mobile.Model/HTMLHelper.cs`, constant `HTMLPrefix`
(**line 110**) and `HTMLFullScreenPrefix` (**line 112**):

Raw-decoded `HTMLPrefix` (line 110) — pretty-printed, the exact bytes are in the
decompiled source:

```html
<html>
  <head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0,
                                   maximum-scale=1.0, user-scalable=no"/>
    <script type="text/javascript">
      function invokeCSCode(data) { invokeCSharpAction(data); }
    </script>
    <script type="text/javascript">
      function invokeCSharpAction(data) { jsBridge.invokeAction(data); }
    </script>
  </head>
  <body style="font-size:15px; word-wrap: break-word;">
    <script src="http://code.jquery.com/jquery-2.1.4.min.js"></script>
```

`HTMLFullScreenPrefix` (line 112) is identical in the shim defn, with additional
CSS and a `<!DOCTYPE html>` for the full-screen message view.

**Call chain, confirmed end-to-end:**

```
  attachment href                          HTML page shim                 Android native
  ───────────────────                      ─────────────                  ──────────────
  javascript:invokeCSCode('att#<GUID>')
          │
          ▼
       invokeCSCode(data)                 (defined in HTMLPrefix @ HTMLHelper.cs:110)
          │
          ▼
       invokeCSharpAction(data)           (defined in HTMLPrefix @ HTMLHelper.cs:110)
          │
          ▼
       jsBridge.invokeAction(data)        (bridge name "jsBridge" @ CustomWebViewHandler.cs:42)
          │
          ▼                               (@JavascriptInterface, @Export("invokeAction") @ JsBridge.cs:20-22)
       JsBridge.InvokeAction(string)
          │
          ▼
       webView.InteractCommand.Execute(data)  (@ JsBridge.cs:112-117)
```

This resolves the apparent discrepancy the submission's prose had — there is no
native method literally named `invokeCSCode`; it's a two-level JS indirection
that ends at `jsBridge.invokeAction`. The reproduction preserves all three
layers: the Kotlin bridge is named `jsBridge` with a `@JavascriptInterface`
method `invokeAction`, and the HTML pages emitted by the Kotlin `HtmlHelper`
include the same `invokeCSCode`/`invokeCSharpAction` shim verbatim, so
attacker-controlled payloads that invoke either name reach the native layer
identically to the real app.

---

## 4. The WebView client — `InternalWebViewClient.cs`

`BVB.EOS.OnlineBanking.UI.Mobile.Droid.Handlers.Helpers/InternalWebViewClient.cs`:

```
 6:  public class InternalWebViewClient : WebViewClient
 7:  {
 8:      public override void OnReceivedSslError(WebView view, SslErrorHandler handler, SslError error)
 9:      {
         …
40:          handler.Proceed();   // unconditional — no URL whitelist, no cert pinning check
         …
         }
62:  }
```

A notable side-observation: **this WebView client overrides `OnReceivedSslError`
to unconditionally call `handler.Proceed()`**, i.e. it silently accepts invalid
TLS certificates on resources this WebView loads (such as the jQuery 2.1.4 CDN
tag pulled over `http://` in `HTMLHelper.cs:110`, which may upgrade to HTTPS on
some networks). That is orthogonal to the stored-XSS sink the brief targets, but
it means the Kotlin reproduction's minimal custom `WebViewClient` can safely
mirror the "no extra defenses" posture — no URL filter, no cert-pinning check —
without diverging from the real app.

---

## 5. Where this is used — the Conversations view

The WebView whose HTML is set to the output of
`HTMLHelper.GetHTMLChatAttachmentSource(att)` is the Conversations detail page.
The ConversationDetailPage and its view-model wire a `Microsoft.Maui.Controls.WebView`
to a `HTMLSource` string property that concatenates `HTMLPrefix` (the shim) + the
`GetHTMLChat*Source` pieces + `HTMLSuffix`. Every registered `WebView` in that
page uses the `CustomWebViewHandler` above (registered in MAUI's handler mapper),
so the same settings apply.

- `BVB.EOS.OnlineBanking.UI.Mobile.Areas.Communication.Conversations/ConversationDetailPage.cs`
  — binds `WebView.Source` to the HTML string (handler intercepts via
  `MapWebSource` at `CustomWebViewHandler.cs:49`).
- `BVB.EOS.OnlineBanking.UI.Mobile.Droid/MainApplication.cs` — registers
  `CustomWebViewHandler` with MAUI at app start.

---

## Summary — what the Kotlin repro must preserve

- **Settings (all four):** `javaScriptEnabled = true`,
  `allowFileAccess = true`, `allowFileAccessFromFileURLs = true`,
  `allowUniversalAccessFromFileURLs = true`.
- **Bridge interface name: exactly `jsBridge`** (case-sensitive).
- **Exposed method on the bridge: exactly `invokeAction(data: String)`**, annotated
  `@JavascriptInterface`.
- **Inline JS shim** in every page the WebView loads:
  `function invokeCSCode(d){invokeCSharpAction(d);}` and
  `function invokeCSharpAction(d){jsBridge.invokeAction(d);}`.
- **The sink template**: literal
  `<a class="download-link" href="javascript:invokeCSCode('att#<GUID>')">…<div>{FileName}</div>…</a>`
  with `{FileName}` interpolated raw (no `HtmlEncode`) — this is what
  `HTMLHelper.cs:904` returns, and the entire purpose of the harness.
