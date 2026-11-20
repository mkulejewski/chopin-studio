package org.chopinstudio.mobile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MidiFramerTest {
    private fun bytes(vararg values: Int) = values.map(Int::toByte).toByteArray()

    @Test fun fragmentedRunningStatusAndControllersPreserveRawData() {
        val messages = mutableListOf<List<Int>>()
        val timestamps = mutableListOf<Long>()
        val errors = mutableListOf<String>()
        val parser = MidiFramer({ data, timestamp ->
            messages += data.map { it.toInt() and 255 }
            timestamps += timestamp
        }, errors::add)
        parser.receive(bytes(0xB3, 88), 0, 2, 10, 11)
        val chord = bytes(99, 12, 0x93, 61, 100, 62, 0, 0x83, 61, 27, 0xB3, 64, 48, 66, 127, 67, 0)
        parser.receive(chord, 1, chord.size - 1, 20, 21)
        assertEquals(listOf(
            listOf(0xB3, 88, 12), listOf(0x93, 61, 100), listOf(0x93, 62, 0),
            listOf(0x83, 61, 27), listOf(0xB3, 64, 48), listOf(0xB3, 66, 127), listOf(0xB3, 67, 0),
        ), messages)
        assertEquals(listOf(10L, 20L, 20L, 20L, 20L, 20L, 20L), timestamps)
        assertTrue(errors.isEmpty())
    }

    @Test fun realtimeDoesNotBreakSysexAndOldTimestampsDoNotReorder() {
        val observed = mutableListOf<Pair<List<Int>, Long>>()
        val parser = MidiFramer({ data, time -> observed += data.map { it.toInt() and 255 } to time },
            { throw AssertionError(it) })
        parser.receive(bytes(0xF0, 0x7D), 0, 2, 9, 10)
        parser.receive(bytes(0xF8, 1, 0xF7, 0x90, 60, 100), 0, 6, 0, 23)
        parser.receive(bytes(60, 0), 0, 2, 11, 26)
        assertEquals(listOf(
            listOf(0xF8) to 23L, listOf(0xF0, 0x7D, 1, 0xF7) to 23L,
            listOf(0x90, 60, 100) to 23L, listOf(0x90, 60, 0) to 23L,
        ), observed)
    }

    @Test fun interruptedMessageReportsLossAndResynchronizes() {
        val observed = mutableListOf<List<Int>>()
        val errors = mutableListOf<String>()
        val parser = MidiFramer({ data, _ -> observed += data.map { it.toInt() and 255 } }, errors::add)
        parser.receive(bytes(0x90, 60, 0x80, 60, 33), 0, 5, 1, 1)
        assertEquals(listOf(listOf(0x80, 60, 33)), observed)
        assertEquals(1, errors.size)
    }
}
