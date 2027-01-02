// Research reproduction of the Bank Van Breda / Bank J. Van Breda mobile client's
// HTMLHelper rendering functions, for the triager-requested PoC on report
// BANKVANBREDA-2DR5X96O.
//
// Source: BVB.EOS.OnlineBanking.UI.Mobile.Model/HTMLHelper.cs
//   - constants HTMLPrefix (line 110) and HTMLSuffix
//   - method GetHTMLChatAttachmentSource(AttachmentDto att) — return statement at
//     HTMLHelper.cs:904 in the full file, or line 67 of the committed evidence
//     snippet at vm-results/03-xss-escalation-evidence/HTMLHelper_GetHTMLChatAttachmentSource.cs
//
// Original C# of the sink (verbatim; see evidence snippet):
//   return $"<a class=\"download-link\" href=\"javascript:invokeCSCode('att#{att.AttachmentID.ToString()}')\">" +
//          "<em><div class=\"icon download\"><!-- DL icon --></div></em>" +
//          "<div>{att.FileName}</div>{text}</a>";
//
// `{att.FileName}` is interpolated RAW. No HtmlEncode. No regex strip. This file
// preserves that behaviour exactly; the server has the only chance to encode it.
// `{text}` is the availability-until / unavailable span (HTMLHelper.cs:865,916) and
// has no bearing on the sink — omitted from this reproduction for brevity.

package be.research.bvbrepro

object HtmlHelper {

    /**
     * Shim scripts the real app injects in every WebView page it renders. Lifted
     * from `HTMLHelper.cs:110` (HTMLPrefix). The two-level indirection is what
     * explains why the attachment href calls `invokeCSCode(...)` even though
     * the Android-side `JsBridge` only exposes `invokeAction` — see
     * `pov/EXTRACTED-webview-config.md` §3 for the full call chain.
     */
    private const val PAGE_HEAD = """
        <!DOCTYPE html>
        <html>
          <head>
            <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no"/>
            <script type="text/javascript">
              function invokeCSCode(data) { invokeCSharpAction(data); }
            </script>
            <script type="text/javascript">
              function invokeCSharpAction(data) { jsBridge.invokeAction(data); }
            </script>
            <style>
              body { font-family: Arial, Helvetica, sans-serif; font-size: 15px; padding: 1rem; }
              .download-link { display: block; padding: .5rem; border: 1px solid #ddd; border-radius: 6px; text-decoration: none; color: #222; }
              .download-link .icon.download { display: inline-block; width: 1rem; height: 1rem; background: #888; vertical-align: middle; margin-right: .5rem; }
              .harness-label { font-size: .8rem; color: #888; margin-top: 1rem; }
            </style>
          </head>
          <body>
    """.trimIndent()

    private const val PAGE_FOOT = """
          </body>
        </html>
    """.trimIndent()

    /**
     * Port of `HTMLHelper.GetHTMLChatAttachmentSource` — the sink.
     *
     * `att.fileName` is interpolated with NO encoding, identical to the C# at
     * `HTMLHelper.cs:904`. If the server stores and returns the filename
     * verbatim, a filename containing e.g. `<img src=x onerror=…>` renders as
     * live DOM in the recipient's WebView.
     */
    fun getHtmlChatAttachmentSource(att: AttachmentDto): String {
        // Verbatim mirror of C# $"...<div>{att.FileName}</div>..." — no transform.
        return """<a class="download-link" href="javascript:invokeCSCode('att#${att.attachmentId}')"><em><div class="icon download"><!-- DL icon --></div></em><div>${att.fileName}</div></a>"""
    }

    /**
     * CONTROL — a hypothetical server-side HTML-entity encoding of the filename
     * before render. The filename is inert text, and the sink renders as a
     * harmless `<div>` with escaped angle-brackets.
     *
     * Demonstrates that the client sink's safety is entirely determined by
     * server behaviour on `AttachmentDto.FileName`. Same client, same template,
     * same WebView settings — only the server-side encoding differs.
     *
     * This function is NOT present in the real app. The real app renders raw;
     * we include this function here to make the A/B explicit for the triager.
     */
    fun getHtmlChatAttachmentSourceServerEncoded(att: AttachmentDto): String {
        val encoded = att.fileName
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\"", "&quot;")
            .replace("'", "&#39;")
        return """<a class="download-link" href="javascript:invokeCSCode('att#${att.attachmentId}')"><em><div class="icon download"><!-- DL icon --></div></em><div>$encoded</div></a>"""
    }

    /**
     * Wraps the sink output in the real app's page head/body chrome so the
     * `invokeCSCode` / `invokeCSharpAction` / `jsBridge.invokeAction` chain is
     * live when the WebView loads the document — matching how the real
     * `ConversationDetailPage` assembles `HTMLPrefix + GetHTMLChat…Source + HTMLSuffix`
     * (cf. `HTMLHelper.cs:110`, HTMLPrefix constant).
     */
    fun buildPage(body: String, label: String): String =
        """$PAGE_HEAD<p class="harness-label">$label</p>$body$PAGE_FOOT"""
}
