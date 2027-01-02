# BVB filename-XSS reproduction (research)

Triager-requested PoC for Intigriti report **BANKVANBREDA-2DR5X96O**
(Bank J. Van Breda & Co — Conversations attachment-filename XSS). Offline,
local-only Android + HTML rig that reproduces the client-side sink exactly as
the decompiled mobile client renders it, so the behaviour the finding
describes can be observed under a controlled WebView identical to the real
app's.

## 1. Purpose & scope

This rig **proves the client-side sink fires** when a filename containing HTML
reaches the WebView unmodified. It mirrors line-for-line, with file:line
citations, the single rendering function the bank's decompiled client uses
(`HTMLHelper.GetHTMLChatAttachmentSource` — `HTMLHelper.cs:904`), the
`addJavascriptInterface` binding (`CustomWebViewHandler.cs:42`), the native
bridge (`JsBridge.cs:20-22`), and the on-page shim that forwards the href's
`invokeCSCode` call to the native layer (`HTMLHelper.cs:110`).

It **does not prove the server returns the filename verbatim**. That is the
single question the researcher cannot answer without an account inside the
eligibility wall (Belgian self-employed KYC), and it is the question this rig
reduces the finding to. The A/B toggle (RAW vs ENCODES) exists so the triager
can see, in one view, what each server behaviour implies for the recipient's
client.

Nothing in this rig contacts any Bank Van Breda or Bank De Kremer host. No
credentials. No `INTERNET` permission in the Android manifest. The HTML
harness runs in-page only; the Android harness loads via
`loadDataWithBaseURL("file:///android_asset/", …)` with no network use.

## 2. Provenance of the C# being reproduced

The decompiled C# was obtained in Track A2 of the researcher's prior work on
this report:

- `be.bankvanbreda.mobile` and `be.bankdekremer.mobile` APKs (same shared
  `BVB.EOS.OnlineBanking.UI.Mobile` codebase, the two Belgian legal entities
  share the mobile client).
- Xamarin/MAUI assemblies embedded in the APK as XABA bundles → extracted
  with the `pyxamstore`-equivalent XABA-v2 pipeline documented in
  `vm-results/02-deep-mobile-analysis.md`.
- Decompiled with `ilspycmd` (free Xamarin/ILSpy command-line) from .NET 8
  assemblies to C# source, tree rooted at `~/bvb_apks/bvb_decompiled_cs/`.

The exact snippets ported in this rig are committed as read-only evidence
under `../../vm-results/03-xss-escalation-evidence/`:

- `HTMLHelper_GetHTMLChatAttachmentSource.cs` — the sink (line 67 of the
  snippet = line 904 of the full `HTMLHelper.cs`).
- `AttachmentDto.cs` — the DTO carrying `fileName`.
- `CreateAttachment.cs` / `FileInfoDto.cs` — the upload request contract.
- `ShowConversationDetailUIProcess_attachment_upload.cs`,
  `RegisterConversationUIProcess_attachment_upload.cs` — the client sites
  that set `FileName = text` verbatim from the picker.
- `SenderTypeCodes.cs` / `ReceiverTypeCodes.cs` — the `OLBUSER` /
  `EMPLOYEE` / `BRANCH` / `HELPDESK` constants that establish the
  cross-user framing.

Part A of the rig (`../EXTRACTED-webview-config.md`) is an independent
re-verification of the WebView configuration against the full
`~/bvb_apks/bvb_decompiled_cs/` tree (not just the committed snippets), with
file:line citations for every setting.

## 3. Source-mapping table — every file cites what it ports

| Rig file | Decompiled source | Status |
|---|---|---|
| `app/src/main/java/be/research/bvbrepro/HtmlHelper.kt` → `getHtmlChatAttachmentSource` | `BVB.EOS.OnlineBanking.UI.Mobile.Model/HTMLHelper.cs:904` | Re-verified in Part A |
| `HtmlHelper.kt` → `PAGE_HEAD` constant (the `invokeCSCode`/`invokeCSharpAction` shim) | `HTMLHelper.cs:110` (`HTMLPrefix`) | Re-verified in Part A |
| `HtmlHelper.kt` → `getHtmlChatAttachmentSourceServerEncoded` (A/B control) | Not present in real app — hypothetical fix, included for the toggle | n/a |
| `app/src/main/java/be/research/bvbrepro/AttachmentDto.kt` | `BVB.EOS.…App.Contracts/AttachmentDto.cs:119-200` (minimal shape — only the two fields the sink reads) | Preserved exactly |
| `app/src/main/java/be/research/bvbrepro/NativeBridge.kt` → `invokeAction` | `BVB.EOS.…Droid.Handlers.Helpers/JsBridge.cs:20-22` (`[Export("invokeAction")]` + `[JavascriptInterface]`) | Re-verified in Part A |
| `app/src/main/java/be/research/bvbrepro/BvbWebViewConfig.kt` → `javaScriptEnabled = true` | `BVB.EOS.…Handlers/CustomWebViewHandler.cs:36` | Re-verified in Part A |
| `BvbWebViewConfig.kt` → `allowFileAccess = true` | `CustomWebViewHandler.cs:37` | Re-verified in Part A |
| `BvbWebViewConfig.kt` → `allowFileAccessFromFileURLs = true` | `CustomWebViewHandler.cs:38` | Re-verified in Part A |
| `BvbWebViewConfig.kt` → `allowUniversalAccessFromFileURLs = true` | `CustomWebViewHandler.cs:39` | Re-verified in Part A |
| `BvbWebViewConfig.kt` → `addJavascriptInterface(bridge, "jsBridge")` | `CustomWebViewHandler.cs:42` (bridge name "jsBridge") | Re-verified in Part A |
| `app/src/main/AndroidManifest.xml` (no `INTERNET`, `usesCleartextTraffic=false`) | Choice for the rig, not ported from the real app (which does talk to the network — not relevant here) | n/a |
| `sink-demo.html` (Chromium-equivalent fallback) | Same sink + shim as the Android rig, one file, in-browser | Re-verified in Part A |

No settings were skipped for sink-material reasons. Two cosmetic settings
from `CustomWebViewHandler.cs:40-41` (`VerticalScrollBarEnabled`, `TextZoom`)
are omitted because they do not affect the sink; the real app's
`InternalWebViewClient` (`InternalWebViewClient.cs`, which unconditionally
accepts SSL errors) is also omitted because the rig loads no network
resources.

## 4. The A/B design — why two buttons

The decompiled sink is unencoded. Whether that is an actual stored XSS
depends entirely on whether the server echoes the filename verbatim or
encodes it on the way out. The buttons materialise both possibilities side
by side so the triager can judge each:

| Button | Function | What it demonstrates |
|---|---|---|
| **Server returns RAW** | `HtmlHelper.getHtmlChatAttachmentSource(att)` (verbatim port of `HTMLHelper.cs:904`) | If the server returns the uploaded filename unchanged, the recipient's WebView executes the payload. This is the real app's behaviour on the client side today — the A/B is forced by the server, not by the client. |
| **Server ENCODES** | `HtmlHelper.getHtmlChatAttachmentSourceServerEncoded(att)` (same template, filename HTML-encoded before concatenation) | If the server HTML-entity-encodes the filename on store or delivery, the client renders the payload as inert text. This is the fix. |

Same WebView, same template, same Kotlin code path. The only difference
between the two renders is whether the filename string carries live HTML
characters at the point of interpolation. That is server state, not client
state.

## 5. The one question for the program

> This rig reduces the finding to a single server-side question the program
> can answer in minutes with source access: **when a client uploads an
> attachment with `AttachmentDto.FileName = "<img src=x onerror=alert(1)>"`,
> does the server store and return that string verbatim to the recipient's
> `GetConversationMessages` / `GetAttachmentMetadata` response, or does it
> HTML-encode it first?**
>
> The "Server returns RAW" button demonstrates the former — a confirmed
> stored XSS via the unencoded interpolation at `HTMLHelper.cs:904`. The
> "Server ENCODES" button demonstrates the latter — mitigated at the server.
>
> Three observations from the client code that bear on where the fix
> belongs:
>
> 1. The sink is static-string interpolation with no encoder (`HTMLHelper.cs:904`).
>    There is no sanitiser on the render side the mobile app can turn on.
> 2. The upload side writes `FileName = text` verbatim
>    (`ShowConversationDetailUIProcess.cs:4268`, `RegisterConversationUIProcess.cs:1041`)
>    from an OS picker whose values are user-controlled. Android and iOS file
>    pickers accept characters like `<` and `>` in filenames.
> 3. The mobile app defines `OLBUSER`, `EMPLOYEE`, `BRANCH`, `HELPDESK` as
>    first-class `SenderType` / `ReceiverType` constants
>    (`SenderTypeCodes.cs:11`, `ReceiverTypeCodes.cs:11`) and branches the
>    render pipeline on them (`HTMLHelper.cs:829`) — the recipient is
>    architecturally a different party from the sender.
>
> If the server returns the filename unencoded on any response that any
> other party's mobile client subsequently renders, the stored XSS chain
> is complete and the finding is cross-user.

## 6. How to reproduce

### `sink-demo.html` — zero setup

```sh
xdg-open intigriti/bank_van_breda/pov/bvb-filename-xss-repro/sink-demo.html
# or on macOS:
open intigriti/bank_van_breda/pov/bvb-filename-xss-repro/sink-demo.html
# or just double-click the file in a file manager.
```

1. Pick a payload from the dropdown (or type one into the text field).
2. Press **Server returns RAW** → an `alert()` fires from the DOM; the
   on-page log shows `jsBridge.invokeAction fired: …` for payloads that
   call `invokeCSCode()`.
3. Press **Server ENCODES** → the same filename renders as inert `<div>`
   text; no alert.
4. The "Exact HTML string being injected" pane shows what was handed to
   `innerHTML` so the sink is auditable from the page itself.

### Android — build + run

With **Android Studio**:

1. `File → Open → intigriti/bank_van_breda/pov/bvb-filename-xss-repro/`.
2. Let Gradle sync; Android Studio will prompt to install any missing SDK
   components.
3. Run on a device or AVD emulator.
4. In the harness: pick payload → **RAW** → `Toast` + alert + Logcat line
   `BVB-REPRO-BRIDGE jsBridge.invokeAction fired: …` for the
   `native-bridge-reach` payload. Press **ENCODES** → inert render, no
   toast, no log line.

With **a license-accepted command-line Android SDK** (anywhere this rig is
cloned):

```sh
cd intigriti/bank_van_breda/pov/bvb-filename-xss-repro
./gradlew assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

`BUILD-LOG.md` has the detailed note on why the VM session that produced
this project did not commit an APK (sandbox classifier blocked `sdkmanager
--licenses`).

## 7. Honest limitations

- **The server-side question is not answered by this rig.** It cannot be.
  The researcher does not have an account inside Bank Van Breda's
  eligibility wall; a single server-side verification (or a test account
  issued for this report) resolves the finding either way.
- **No live staff client observed.** The architectural cross-user path is
  grounded on the mobile app's own API-contract enum values and the render
  pipeline's explicit branch on them, not on a captured staff-side
  rendering. If the bank's staff dashboard sanitises filenames before
  render, that would mitigate the cross-user case even if the mobile→mobile
  case is not directly exploitable.
- **Payloads are illustrative.** The four shipped payloads are the
  textbook XSS tests; real exploitation would tailor the payload to the
  WebView's actual DOM (e.g. reading the authenticated session's state via
  the `jsBridge` shim). The rig does not include an exploit payload — it
  only tests the sink.
- **The HTML harness is Chromium, not Android WebView.** Android WebView
  is Chromium-based, so sink behaviour is equivalent, but features like
  the `@JavascriptInterface` bridge only exist in Android WebView. The
  `sink-demo.html` stubs the bridge with an on-page JS object of the same
  name, which demonstrates the call reach but not the JNI boundary. The
  Android APK demonstrates the JNI boundary.

## 8. Relation to earlier Track B deliverables

This rig is the dynamic reproduction companion to the static evidence in
`../../vm-results/03-xss-escalation.md`. The static evidence catalogued
every raw HTML sink in `HTMLHelper.cs` and ranked `att.FileName` as the
new, previously-unframed cross-user candidate; this rig lets that
candidate be observed at runtime. Together they are intended to be enough
material for the triager to re-open the finding or to issue test
credentials for the server-side verification the rig makes explicit.
