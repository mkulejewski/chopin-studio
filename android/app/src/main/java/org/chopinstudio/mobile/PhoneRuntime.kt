package org.chopinstudio.mobile

import android.content.Context
import android.content.Intent
import androidx.core.content.ContextCompat
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.io.File
import java.util.concurrent.CompletableFuture
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/** Process owner. The Activity is a replaceable surface and never owns a take. */
internal object PhoneRuntime {
    private val worker = Executors.newSingleThreadExecutor()
    @Volatile private var authorization: CompletableFuture<Boolean>? = null
    private var engine: PyObject? = null
    private var module: PyObject? = null
    private var transport: MidiTransport? = null

    internal fun engine(context: Context): PyObject {
        engine?.let { return it }
        if (!Python.isStarted()) Python.start(AndroidPlatform(context))
        val source = context.assets.open("content.json").bufferedReader().use { it.readText() }
        val root = File(context.noBackupFilesDir, "progress")
        val midi = MidiTransport(context)
        val library = Python.getInstance().getModule("chopin.mobile_studio")
        return library.callAttr("create", root.path, source, midi).also {
            module = library
            transport = midi
            engine = it
        }
    }

    fun invoke(context: Context, operation: String, args: JSONObject, reply: (Result<String>) -> Unit) {
        val app = context.applicationContext
        worker.execute {
            reply(runCatching {
                val studio = engine(app)
                if (operation in setOf("start", "restart", "practice_start", "expanding_review")) {
                    val state = JSONObject(call(studio, "state", JSONObject()))
                    val port = state.getJSONObject("device").optString("connected", "")
                    check(port.isNotEmpty() && transport?.canRecord(port) == true) {
                        "Connect a USB MIDI instrument and grant access in Settings."
                    }
                    arm(app)
                    studio.put("foreground", PyObject.fromJava(true))
                }
                call(studio, operation, args)
            })
        }
    }

    private fun call(studio: PyObject, operation: String, args: JSONObject): String =
        module!!.callAttr("call", studio, operation, args.toString()).toString()

    private fun arm(context: Context) {
        val ready = CompletableFuture<Boolean>()
        authorization = ready
        try {
            ContextCompat.startForegroundService(
                context, Intent(context, RecordingService::class.java),
            )
            check(ready.get(4, TimeUnit.SECONDS)) {
                "Android did not allow the MIDI recording service to start."
            }
        } finally {
            authorization = null
        }
    }

    fun notificationReady(success: Boolean) {
        authorization?.complete(success)
    }

    fun captureState(result: (Boolean) -> Unit) {
        worker.execute {
            val studio = engine
            result(
                studio != null && runCatching {
                    studio.callAttr("service_state").toBoolean()
                }.getOrElse {
                    runCatching { studio.callAttr("service_failed") }
                    false
                },
            )
        }
    }

    fun stop(result: () -> Unit = {}) {
        worker.execute {
            engine?.let {
                runCatching {
                    it.put("foreground", PyObject.fromJava(false))
                    it.callAttr("stop")
                }
            }
            result()
        }
    }

    fun discard(result: () -> Unit = {}) {
        worker.execute {
            val current = engine
            engine = null
            transport = null
            runCatching { current?.callAttr("close") }
            result()
        }
    }
}
