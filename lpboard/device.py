"""Launchpad Mini MK3 driver: programmer mode, RGB LEDs, button input, reconnects."""
import logging
import threading

import mido

from . import grid

log = logging.getLogger(__name__)

HEADER = [0x00, 0x20, 0x29, 0x02, 0x0D]
MODEL_MARKERS = ("LPMiniMK3", "Launchpad Mini MK3")


def _pick(names, hint, win_marker):
    if hint:
        for n in names:
            if hint in n:
                return n
        return None
    mk3 = [n for n in names if any(m in n for m in MODEL_MARKERS)]
    # Windows names the second ("MIDI") interface MIDIIN2/MIDIOUT2 (...).
    for n in mk3:
        if win_marker in n:
            return n
    # Linux/ALSA names say DAW for the first interface; programmer mode lives on the other.
    non_daw = [n for n in mk3 if "DAW" not in n]
    return non_daw[-1] if non_daw else None


class Launchpad:
    def __init__(self, on_button, port_hint: str = ""):
        """on_button(row, col, pressed: bool) is called from the MIDI thread."""
        self.on_button = on_button
        self.port_hint = port_hint
        self.out = None
        self.inp = None
        self.out_name = None
        self.last = {}
        self.lock = threading.Lock()

    @property
    def connected(self):
        return self.out is not None

    def connect(self) -> bool:
        out_name = _pick(mido.get_output_names(), self.port_hint, "MIDIOUT2")
        in_name = _pick(mido.get_input_names(), self.port_hint, "MIDIIN2")
        if not out_name or not in_name:
            return False
        try:
            self.out = mido.open_output(out_name)
            self.inp = mido.open_input(in_name, callback=self._on_msg)
        except (OSError, IOError) as e:
            # On Windows this usually means another program (a DAW) has the port.
            log.warning("Couldn't open Launchpad ports (%s). Is a DAW using it?", e)
            self._close_ports()
            return False
        self.out_name = out_name
        self.last = {}
        self._sysex([0x0E, 0x01])  # programmer mode
        log.info("Connected to %s / %s", out_name, in_name)
        return True

    def still_present(self) -> bool:
        try:
            return self.out_name in mido.get_output_names()
        except Exception:
            return False

    def _sysex(self, data):
        self.out.send(mido.Message("sysex", data=HEADER + list(data)))

    def _on_msg(self, msg):
        if msg.type == "note_on" or msg.type == "note_off":
            pressed = msg.type == "note_on" and msg.velocity > 0
            rc = grid.from_id(msg.note)
        elif msg.type == "control_change":
            pressed = msg.value > 0
            rc = grid.from_id(msg.control)
        else:
            return
        if rc[0] == 0 and not 1 <= rc[1] <= 8:
            return  # logo / unknown
        try:
            self.on_button(rc[0], rc[1], pressed)
        except Exception:
            log.exception("button handler failed")

    def send_frame(self, frame: dict):
        """frame: {(row, col): (r, g, b) 0..255}. Only changed LEDs are sent."""
        if not self.out:
            return
        changes = []
        for rc in grid.ALL:
            r, g, b = frame.get(rc, (0, 0, 0))
            v = (int(r) >> 1, int(g) >> 1, int(b) >> 1)
            if self.last.get(rc) != v:
                changes.append((rc, v))
        if not changes:
            return
        data = [0x03]
        for (row, col), (r, g, b) in changes:
            data += [3, grid.led_id(row, col), r, g, b]
        with self.lock:
            try:
                self._sysex(data)
            except Exception as e:
                log.warning("Launchpad write failed (%s); will reconnect", e)
                self._close_ports()
                return
        for rc, v in changes:
            self.last[rc] = v

    def _close_ports(self):
        for p in (self.inp, self.out):
            try:
                if p:
                    p.close()
            except Exception:
                pass
        self.inp = self.out = None
        self.out_name = None

    def close(self):
        if self.out:
            try:
                self.send_frame({})
                self._sysex([0x0E, 0x00])  # back to live mode / previous layout
            except Exception:
                pass
        self._close_ports()
