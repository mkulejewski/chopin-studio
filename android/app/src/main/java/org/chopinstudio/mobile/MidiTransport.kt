package org.chopinstudio.mobile

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.midi.MidiDevice
import android.media.midi.MidiDeviceInfo
import android.media.midi.MidiManager
import android.media.midi.MidiOutputPort
import android.media.midi.MidiReceiver
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Handler
import android.os.Looper
import java.io.Closeable
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

class MidiTransport(private val context: Context) {
    private val midi = context.getSystemService(MidiManager::class.java)
    private val usb = context.getSystemService(UsbManager::class.java)
    private val handler = Handler(Looper.getMainLooper())

    private data class Input(val key: String, val info: MidiDeviceInfo, val number: Int)

    @Suppress("DEPRECATION")
    private fun inputs(): List<Input> {
        val ports = midi?.devices.orEmpty().flatMap { info ->
            if (info.type != MidiDeviceInfo.TYPE_USB) return@flatMap emptyList()
            val name = info.properties.getString(MidiDeviceInfo.PROPERTY_NAME) ?: "USB piano"
            val serial = info.properties.getString(MidiDeviceInfo.PROPERTY_SERIAL_NUMBER)
            val instrument = if (serial.isNullOrBlank()) name else "$name ($serial)"
            info.ports.filter { it.type == MidiDeviceInfo.PortInfo.TYPE_OUTPUT }.map { port ->
                val label = port.name.takeUnless { it.isNullOrBlank() } ?: "MIDI out"
                Input("$instrument · $label ${port.portNumber + 1}", info, port.portNumber)
            }
        }
        val duplicateNames = ports.groupingBy { it.key }.eachCount()
        return ports.map { input ->
            if (duplicateNames[input.key] == 1) input
            else input.copy(key = "${input.key} [${input.info.id}]")
        }
    }

    fun portIds(): Array<String> = inputs().map { it.key }.toTypedArray()

    @Suppress("DEPRECATION")
    private fun usbDevice(info: MidiDeviceInfo): UsbDevice? {
        val direct = info.properties.getParcelable<UsbDevice>(MidiDeviceInfo.PROPERTY_USB_DEVICE)
        if (direct != null) return direct
        val candidates = usb?.deviceList?.values.orEmpty().filter { device ->
            (0 until device.interfaceCount).any {
                val iface = device.getInterface(it)
                iface.interfaceClass == 1 && iface.interfaceSubclass == 3
            }
        }
        return candidates.singleOrNull()
    }

    fun canRecord(port: String): Boolean {
        val input = inputs().firstOrNull { it.key == port } ?: return false
        val device = usbDevice(input.info) ?: return false
        return usb?.hasPermission(device) == true
    }

    fun requestAccess(port: String) {
        val input = inputs().firstOrNull { it.key == port } ?: error("USB MIDI input is unavailable.")
        val device = usbDevice(input.info) ?: error("Android could not identify the selected USB instrument.")
        if (!usb.hasPermission(device)) {
            val result = PendingIntent.getBroadcast(
                context, 0, Intent("org.chopinstudio.mobile.USB_ACCESS").setPackage(context.packageName),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            )
            usb.requestPermission(device, result)
        }
    }

    fun open(port: String): MidiStream {
        val input = inputs().firstOrNull { it.key == port } ?: error("MIDI input disconnected.")
        if (!canRecord(port)) error("Choose the piano in Settings and allow USB access.")
        val ready = CountDownLatch(1)
        val result = AtomicReference<MidiDevice?>()
        val openGate = Any()
        var cancelled = false
        midi.openDevice(input.info, { device ->
            synchronized(openGate) {
                if (cancelled) device?.close() else result.set(device)
                ready.countDown()
            }
        }, handler)
        if (!ready.await(1500, TimeUnit.MILLISECONDS)) {
            synchronized(openGate) {
                cancelled = true
                result.getAndSet(null)?.close()
            }
            error("Timed out opening MIDI input.")
        }
        val device = result.get() ?: error("Android could not open the USB MIDI device.")
        try {
            val output = device.openOutputPort(input.number) ?: error("The MIDI port is unavailable.")
            return MidiStream(midi, input.info.id, device, output, handler)
        } catch (failure: Exception) {
            device.close()
            throw failure
        }
    }
}

data class MidiPacket(@JvmField val bytes: ByteArray, @JvmField val nanos: Long)

class MidiStream(
    private val manager: MidiManager,
    private val deviceId: Int,
    private val device: MidiDevice,
    private val output: MidiOutputPort,
    handler: Handler,
) : Closeable {
    private val queue = ArrayBlockingQueue<MidiPacket>(512)
    private val failure = AtomicReference<String?>()
    private val drain = java.lang.Object()
    private var accepted = 0L
    private var consumed = 0L
    @Volatile private var closed = false
    private val parser = MidiFramer({ bytes, nanos ->
        synchronized(drain) {
            if (queue.offer(MidiPacket(bytes, nanos))) accepted++
            else failure.compareAndSet(null, "Android MIDI queue overflow. Events were lost.")
        }
    }, { failure.compareAndSet(null, it) })
    private val receiver = object : MidiReceiver() {
        @Synchronized
        override fun onSend(data: ByteArray, offset: Int, count: Int, timestamp: Long) {
            if (!closed) parser.receive(data, offset, count, timestamp, System.nanoTime())
        }
    }
    private val callback = object : MidiManager.DeviceCallback() {
        override fun onDeviceRemoved(info: MidiDeviceInfo) {
            if (info.id == deviceId) failure.compareAndSet(null, "USB MIDI device disconnected.")
        }
    }

    init {
        output.connect(receiver)
        @Suppress("DEPRECATION")
        manager.registerDeviceCallback(callback, handler)
    }

    fun next(): MidiPacket? = if (closed) null else queue.poll(120, TimeUnit.MILLISECONDS)
    fun error(): String? = failure.get()

    fun complete() = synchronized(drain) {
        consumed++
        drain.notifyAll()
    }

    fun flush(): Boolean {
        val until = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(400)
        synchronized(drain) {
            val goal = accepted
            while (consumed < goal && !closed) {
                val remain = until - System.nanoTime()
                if (remain <= 0) return false
                TimeUnit.NANOSECONDS.timedWait(drain, remain)
            }
            return consumed >= goal && failure.get() == null && !closed
        }
    }

    override fun close() {
        synchronized(receiver) { closed = true }
        synchronized(drain) { drain.notifyAll() }
        try {
            manager.unregisterDeviceCallback(callback)
            output.disconnect(receiver)
        } finally {
            try {
                output.close()
            } finally {
                device.close()
                queue.clear()
            }
        }
    }
}
