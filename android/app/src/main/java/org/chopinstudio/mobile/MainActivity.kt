package org.chopinstudio.mobile

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebViewAssetLoader
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONObject
import org.json.JSONTokener
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private lateinit var web: WebView
    private var exiting = false
    private var documentReply: ((Result<String>) -> Unit)? = null
    private var documentText: String? = null
    private val io = Executors.newSingleThreadExecutor()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val frame = FrameLayout(this).apply { setBackgroundColor(0xff151719.toInt()) }
        setContentView(frame)
        ViewCompat.setOnApplyWindowInsetsListener(frame) { view, insets ->
            val margins = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            view.setPadding(margins.left, margins.top, margins.right, margins.bottom)
            insets
        }
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            AlertDialog.Builder(this).setMessage("Update Android System WebView to open Chopin Studio.")
                .setPositiveButton("Close") { _, _ -> finish() }.show()
            return
        }
        web = WebView(this)
        frame.addView(web, FrameLayout.LayoutParams(-1, -1))
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = false
            allowFileAccess = false
            allowContentAccess = false
            blockNetworkLoads = true
            setSupportZoom(false)
        }
        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this)).build()
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
                val url = request.url
                if (url.scheme == "https" && url.host == HOST && url.path?.startsWith("/assets/ui/") == true) {
                    loader.shouldInterceptRequest(url)?.let { return it }
                }
                return WebResourceResponse("text/plain", "utf-8", 403, "Forbidden", emptyMap(),
                    ByteArrayInputStream(ByteArray(0)))
            }
        }
        WebViewCompat.addWebMessageListener(web, "chopinNative", setOf(ORIGIN)) { _, message, _, mainFrame, channel ->
            if (!mainFrame || exiting) return@addWebMessageListener
            val raw = message.data ?: return@addWebMessageListener
            if (raw.length > MAX_MESSAGE) return@addWebMessageListener
            val request = runCatching { JSONObject(raw) }.getOrNull() ?: return@addWebMessageListener
            val id = request.optInt("id", -1)
            val operation = request.optString("operation")
            val args = request.optJSONObject("args") ?: JSONObject()
            val reply: (Result<String>) -> Unit = { result ->
                runOnUiThread {
                    if (!isDestroyed) {
                        val response = JSONObject().put("id", id)
                        result.fold(
                            { response.put("data", JSONTokener(it).nextValue()) },
                            { response.put("error", messageFor(it)) },
                        )
                        channel.postMessage(response.toString())
                    }
                }
            }
            when (operation) {
                "app_version" -> reply(Result.success(JSONObject.quote(BuildConfig.VERSION_NAME)))
                "notifications" -> {
                    if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                        requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 29)
                    }
                    reply(Result.success("true"))
                }
                "pick_progress" -> openDocument(false, null, reply)
                "save_progress", "share_progress" -> export(operation == "share_progress", reply)
                "exit" -> {
                    reply(Result.success("true"))
                    exit()
                }
                in COMMANDS -> PhoneRuntime.invoke(applicationContext, operation, args, reply)
                else -> reply(Result.failure(IllegalArgumentException("Unknown phone action.")))
            }
        }
        web.loadUrl("$ORIGIN/assets/ui/index.html")
    }

    private fun messageFor(failure: Throwable) =
        if (failure is com.chaquo.python.PyException) {
            val message = failure.message.orEmpty()
            if (message.startsWith("ValueError: ")) message.removePrefix("ValueError: ").lineSequence().first()
            else "The phone engine could not complete this action."
        } else failure.message ?: "The phone could not complete this action."

    private fun export(share: Boolean, reply: (Result<String>) -> Unit) {
        PhoneRuntime.invoke(applicationContext, "export", JSONObject()) { result ->
            result.fold(
                { text ->
                    runOnUiThread {
                        if (isDestroyed || exiting) return@runOnUiThread
                        if (share) {
                            io.execute {
                                val shared = runCatching {
                                    val folder = File(cacheDir, "share").apply { mkdirs() }
                                    val path = File(folder, "chopin-learning-progress-v1.json")
                                    path.writeText(text)
                                    FileProvider.getUriForFile(this, "$packageName.progress", path)
                                }
                                runOnUiThread {
                                    shared.fold({ uri ->
                                        if (isDestroyed || exiting) return@fold
                                        val intent = Intent(Intent.ACTION_SEND).apply {
                                            type = "application/json"
                                            putExtra(Intent.EXTRA_STREAM, uri)
                                            clipData = ClipData.newRawUri("Learning progress", uri)
                                            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                                        }
                                        startActivity(Intent.createChooser(intent, "Share Learning progress"))
                                        val notice = "Share sheet opened."
                                        PhoneRuntime.invoke(applicationContext, "transfer_saved", JSONObject().put("status", notice)) {}
                                        reply(Result.success(JSONObject.quote(notice)))
                                    }, { reply(Result.failure(it)) })
                                }
                            }
                        } else openDocument(true, text, reply)
                    }
                },
                { reply(Result.failure(it)) },
            )
        }
    }

    @Suppress("DEPRECATION")
    private fun openDocument(save: Boolean, text: String?, reply: (Result<String>) -> Unit) {
        if (documentReply != null) {
            reply(Result.failure(IllegalStateException("A document picker is already open.")))
            return
        }
        documentReply = reply
        documentText = text
        val intent = Intent(if (save) Intent.ACTION_CREATE_DOCUMENT else Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType(if (save) "application/json" else "*/*")
        if (save) intent.putExtra(Intent.EXTRA_TITLE, "chopin-learning-progress-v1.json")
        runCatching { startActivityForResult(intent, if (save) SAVE else OPEN) }
            .onFailure {
                documentReply = null
                documentText = null
                reply(Result.failure(it))
            }
    }

    @Deprecated("System document picker result")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode !in setOf(OPEN, SAVE)) return
        val reply = documentReply ?: return
        val text = documentText
        documentReply = null
        documentText = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null) {
            reply(Result.success("null"))
            return
        }
        io.execute {
            reply(runCatching {
                if (requestCode == SAVE) {
                    checkNotNull(contentResolver.openOutputStream(uri, "wt")).use { it.write(checkNotNull(text).toByteArray()) }
                    val notice = "Progress file saved."
                    PhoneRuntime.invoke(applicationContext, "transfer_saved", JSONObject().put("status", notice)) {}
                    JSONObject.quote(notice)
                } else JSONObject.quote(readDocument(uri))
            })
        }
    }

    private fun readDocument(uri: Uri): String {
        check(uri.scheme == "content") { "Choose a progress file from the system picker." }
        return checkNotNull(contentResolver.openInputStream(uri)).use { input ->
            val result = ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            var count = input.read(buffer)
            while (count != -1) {
                check(result.size() + count <= MAX_DOCUMENT) { "Learning progress file is too large." }
                result.write(buffer, 0, count)
                count = input.read(buffer)
            }
            result.toString("UTF-8")
        }
    }

    private fun exit() {
        if (exiting) return
        exiting = true
        PhoneRuntime.discard {
            runOnUiThread {
                stopService(Intent(this, RecordingService::class.java))
                finishAndRemoveTask()
            }
        }
    }

    @Deprecated("Back confirms explicit discard")
    override fun onBackPressed() {
        AlertDialog.Builder(this).setTitle("Exit and discard?")
            .setMessage("Temporary takes and analysis will be discarded. Learning progress is kept.")
            .setNegativeButton("Stay", null)
            .setPositiveButton("Exit and discard") { _, _ -> exit() }.show()
    }

    override fun onDestroy() {
        if (isFinishing && !exiting) PhoneRuntime.discard()
        if (::web.isInitialized) {
            WebViewCompat.removeWebMessageListener(web, "chopinNative")
            (web.parent as? FrameLayout)?.removeView(web)
            web.destroy()
        }
        io.shutdown()
        super.onDestroy()
    }

    private companion object {
        const val HOST = "appassets.androidplatform.net"
        const val ORIGIN = "https://$HOST"
        const val OPEN = 41
        const val SAVE = 42
        const val MAX_DOCUMENT = 4 * 1024 * 1024
        const val MAX_MESSAGE = 5 * 1024 * 1024
        val COMMANDS = setOf("state", "score", "progress", "workspace", "select", "device", "hand", "manual",
            "browse", "resume", "practice_start", "practice_finish", "start", "finish", "pause", "restart",
            "peek", "pedal", "continue", "import", "expanding_review", "objective")
    }
}
