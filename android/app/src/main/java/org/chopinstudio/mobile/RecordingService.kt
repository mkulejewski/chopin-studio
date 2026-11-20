package org.chopinstudio.mobile

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.drawable.Icon
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import androidx.core.app.ServiceCompat

class RecordingService : Service() {
    private val main = Handler(Looper.getMainLooper())
    private var startId = 0
    private var idlePolls = 0
    private var alive = false
    private var renewWakeAt = 0L
    private val wakeLock by lazy {
        getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ChopinStudio:MidiCapture")
            .apply { setReferenceCounted(false) }
    }

    private val monitor = object : Runnable {
        override fun run() {
            val generation = startId
            PhoneRuntime.captureState { active ->
                main.post {
                    if (alive && generation == startId) {
                        if (active) keepAwake() else releaseWakeLock()
                        idlePolls = if (active) 0 else idlePolls + 1
                        if (idlePolls >= 4) finish(generation)
                        else main.postDelayed(this, 350)
                    }
                }
            }
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, id: Int): Int {
        startId = id
        main.removeCallbacks(monitor)
        if (intent?.action == STOP) {
            PhoneRuntime.stop { main.post { finish(id) } }
            return START_NOT_STICKY
        }
        try {
            ServiceCompat.startForeground(
                this, NOTIFICATION, notification(),
                if (Build.VERSION.SDK_INT >= 29) ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE else 0,
            )
            keepAwake()
            alive = true
            idlePolls = 0
            PhoneRuntime.notificationReady(true)
            main.postDelayed(monitor, 250)
        } catch (_: Exception) {
            releaseWakeLock()
            PhoneRuntime.notificationReady(false)
            stopSelfResult(id)
        }
        return START_NOT_STICKY
    }

    private fun notification(): Notification {
        val channel = "midi_capture"
        val manager = getSystemService(NotificationManager::class.java)
        if (Build.VERSION.SDK_INT >= 26) {
            manager.createNotificationChannel(NotificationChannel(channel, "MIDI capture", NotificationManager.IMPORTANCE_LOW))
        }
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE,
        )
        val stop = PendingIntent.getService(
            this, 1, Intent(this, RecordingService::class.java).setAction(STOP),
            PendingIntent.FLAG_IMMUTABLE,
        )
        @Suppress("DEPRECATION")
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, channel) else Notification.Builder(this)
        return builder.setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle("Chopin Studio MIDI")
            .setContentText("MIDI capture is active or waiting for the next attempt.")
            .setContentIntent(open)
            .addAction(Notification.Action.Builder(Icon.createWithResource(this, android.R.drawable.ic_media_pause), "Stop", stop).build())
            .setOngoing(true)
            .build()
    }

    private fun keepAwake() {
        val now = SystemClock.elapsedRealtime()
        if (now >= renewWakeAt) {
            wakeLock.acquire(60_000)
            renewWakeAt = now + 50_000
        }
    }

    private fun releaseWakeLock() {
        if (renewWakeAt > 0L) {
            if (wakeLock.isHeld) wakeLock.release()
            renewWakeAt = 0
        }
    }

    private fun finish(id: Int) {
        if (id != startId) return
        alive = false
        releaseWakeLock()
        main.removeCallbacks(monitor)
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelfResult(id)
    }

    override fun onTaskRemoved(rootIntent: Intent?) {
        PhoneRuntime.discard { main.post { finish(startId) } }
        super.onTaskRemoved(rootIntent)
    }

    override fun onDestroy() {
        val interrupted = alive
        alive = false
        releaseWakeLock()
        main.removeCallbacksAndMessages(null)
        if (interrupted) PhoneRuntime.stop()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private companion object {
        const val STOP = "org.chopinstudio.mobile.STOP_MIDI"
        const val NOTIFICATION = 70
    }
}
