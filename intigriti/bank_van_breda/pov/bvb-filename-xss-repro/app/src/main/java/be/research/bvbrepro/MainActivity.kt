// Harness Activity for the Bank Van Breda filename-XSS PoC.
//
// Hosts: payload picker (drop-down from assets/payloads.json), free-text
// filename field, two side-by-side buttons (Server returns RAW / Server
// ENCODES), a WebView that renders the resulting HTML, and a read-only
// textbox that prints the exact HTML string being loaded so the viewer can
// read the sink output.
//
// No network. Nothing talks to a bank host. No file handles beyond the
// bundled assets/payloads.json.

package be.research.bvbrepro

import android.annotation.SuppressLint
import android.os.Bundle
import android.util.Log
import android.view.View
import android.webkit.WebView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONArray
import java.util.UUID

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var bridge: NativeBridge
    private lateinit var htmlPreview: TextView
    private lateinit var filenameInput: EditText
    private lateinit var payloadSpinner: Spinner

    private data class Payload(val label: String, val fileName: String)
    private var payloads: List<Payload> = emptyList()

    @SuppressLint("SetTextI18n")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        webView = findViewById(R.id.webview)
        htmlPreview = findViewById(R.id.html_preview)
        filenameInput = findViewById(R.id.filename_input)
        payloadSpinner = findViewById(R.id.payload_spinner)

        bridge = NativeBridge { data ->
            runOnUiThread {
                Toast.makeText(
                    this,
                    "jsBridge.invokeAction fired: $data",
                    Toast.LENGTH_LONG,
                ).show()
            }
        }
        BvbWebViewConfig.apply(webView, bridge)

        payloads = loadPayloads()
        payloadSpinner.adapter = ArrayAdapter(
            this,
            android.R.layout.simple_spinner_dropdown_item,
            payloads.map { it.label } + "(custom — use text box)",
        )
        payloadSpinner.setSelection(0)
        filenameInput.setText(payloads[0].fileName)
        payloadSpinner.onItemSelectedListener =
            object : android.widget.AdapterView.OnItemSelectedListener {
                override fun onItemSelected(
                    parent: android.widget.AdapterView<*>?,
                    view: View?,
                    position: Int,
                    id: Long,
                ) {
                    if (position < payloads.size) {
                        filenameInput.setText(payloads[position].fileName)
                    }
                }

                override fun onNothingSelected(p: android.widget.AdapterView<*>?) = Unit
            }

        findViewById<Button>(R.id.btn_raw).setOnClickListener { renderRaw() }
        findViewById<Button>(R.id.btn_encoded).setOnClickListener { renderEncoded() }

        Log.i(TAG, "harness ready — all payloads loaded, WebView configured")
    }

    private fun loadPayloads(): List<Payload> {
        val raw = assets.open("payloads.json").bufferedReader().use { it.readText() }
        val arr = JSONArray(raw)
        return (0 until arr.length()).map { i ->
            val o = arr.getJSONObject(i)
            Payload(o.getString("label"), o.getString("fileName"))
        }
    }

    private fun renderRaw() {
        val att = AttachmentDto(
            attachmentId = UUID.randomUUID().toString(),
            fileName = filenameInput.text.toString(),
        )
        val body = HtmlHelper.getHtmlChatAttachmentSource(att)
        val page = HtmlHelper.buildPage(
            body = body,
            label = "Rendering mode: SERVER RETURNS RAW (mirrors real app behaviour at HTMLHelper.cs:904)",
        )
        htmlPreview.text = page
        webView.loadDataWithBaseURL(
            "file:///android_asset/",
            page,
            "text/html",
            "UTF-8",
            null,
        )
        Log.i(TAG, "renderRaw: loaded ${page.length} chars of HTML")
    }

    private fun renderEncoded() {
        val att = AttachmentDto(
            attachmentId = UUID.randomUUID().toString(),
            fileName = filenameInput.text.toString(),
        )
        val body = HtmlHelper.getHtmlChatAttachmentSourceServerEncoded(att)
        val page = HtmlHelper.buildPage(
            body = body,
            label = "Rendering mode: SERVER HTML-ENCODES (hypothetical — the fix)",
        )
        htmlPreview.text = page
        webView.loadDataWithBaseURL(
            "file:///android_asset/",
            page,
            "text/html",
            "UTF-8",
            null,
        )
        Log.i(TAG, "renderEncoded: loaded ${page.length} chars of HTML")
    }

    companion object {
        const val TAG = "BVB-REPRO-HARNESS"
    }
}
