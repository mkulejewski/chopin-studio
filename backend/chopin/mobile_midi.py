"""Adapt the native bounded Android MIDI stream to the Stage 1 input contract."""

import threading

import mido

from .platform.interfaces import MidiEvent, MidiPort


class AndroidInput:
    def __init__(self, transport):
        self.transport = transport
        self.connection = None

    def inputs(self):
        return [MidiPort(str(name)) for name in self.transport.portIds()]

    def open_input(self, port, receive, report_error):
        self.connection = AndroidConnection(self.transport.open(port), receive, report_error)
        return self.connection

    def flush(self):
        connection = self.connection
        return (connection is not None and not connection.closed.is_set()
                and not connection.failed.is_set() and bool(connection.stream.flush())
                and not connection.failed.is_set())


class AndroidConnection:
    def __init__(self, stream, receive, report_error):
        self.stream = stream
        self.closed = threading.Event()
        self.failed = threading.Event()

        def fail(message):
            self.failed.set()
            report_error(message)

        def dispatch():
            try:
                while not self.closed.is_set():
                    failure = stream.error()
                    if failure:
                        fail(str(failure))
                        return
                    packet = stream.next()
                    if packet is None:
                        continue
                    try:
                        data = [int(byte) & 255 for byte in packet.bytes]
                        msg = mido.Message.from_bytes(data)
                        receive(MidiEvent(int(packet.nanos), msg.dict()))
                    except Exception:
                        self.failed.set()  # Close the pass gate before acknowledging this packet.
                        raise
                    finally:
                        stream.complete()
            except Exception:
                if not self.closed.is_set():
                    fail('Android MIDI stream could not deliver a complete message.')

        self.worker = threading.Thread(target=dispatch, name='android-midi-delivery', daemon=True)
        self.worker.start()

    def close(self):
        self.closed.set()
        try:
            self.stream.close()
        finally:
            self.worker.join(timeout=1)
