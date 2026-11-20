package org.chopinstudio.mobile

/** Frames MIDI 1.0 without changing note or controller payloads. */
internal class MidiFramer(
    private val emit: (ByteArray, Long) -> Unit,
    private val fail: (String) -> Unit,
) {
    private val buffer = ByteArray(4096)
    private var count = 0
    private var status = 0
    private var running = 0
    private var length = 0
    private var sysex = false
    private var droppingSysex = false
    private var started = 0L
    private var last = 0L

    fun receive(bytes: ByteArray, offset: Int, size: Int, timestamp: Long, now: Long) {
        val time = timestamp.takeIf { it in 1..now } ?: now
        for (i in offset until offset + size) {
            val byte = bytes[i].toInt() and 255
            if (byte >= 0xF8) {
                if (byte != 0xF9 && byte != 0xFD) publish(byteArrayOf(bytes[i]), time)
                continue
            }
            if (sysex || droppingSysex) {
                if (byte == 0xF7) {
                    if (sysex && count < buffer.size) {
                        buffer[count++] = bytes[i]
                        publish(buffer.copyOf(count), started)
                    } else if (sysex) {
                        fail("MIDI system-exclusive message exceeds the capture limit.")
                    }
                    sysex = false
                    droppingSysex = false
                    count = 0
                    continue
                }
                if (byte < 0x80) {
                    if (sysex && count < buffer.size) {
                        buffer[count++] = bytes[i]
                    } else if (sysex) {
                        sysex = false
                        droppingSysex = true
                        fail("MIDI system-exclusive message exceeds the capture limit.")
                    }
                    continue
                }
                if (sysex) fail("Interrupted MIDI system-exclusive message.")
                sysex = false
                droppingSysex = false
                count = 0
            }
            if (byte >= 0x80) {
                if (count > 0) fail("Interrupted MIDI message.")
                running = if (byte < 0xF0) byte else 0
                status = byte
                started = time
                buffer[0] = bytes[i]
                count = 1
                length = when (byte) {
                    0xF0 -> { sysex = true; continue }
                    0xF1, 0xF3 -> 2
                    0xF2 -> 3
                    0xF6 -> 1
                    in 0x80..0xEF -> if (byte and 0xE0 == 0xC0) 2 else 3
                    else -> { count = 0; continue }
                }
            } else {
                if (count == 0) {
                    if (running == 0) {
                        fail("MIDI data arrived without a status byte.")
                        continue
                    }
                    status = running
                    buffer[0] = status.toByte()
                    started = time
                    count = 1
                }
                buffer[count++] = bytes[i]
            }
            if (count == length) {
                publish(buffer.copyOf(count), started)
                count = 0
            }
        }
    }

    private fun publish(bytes: ByteArray, timestamp: Long) {
        last = maxOf(last, timestamp)
        emit(bytes, last)
    }
}
