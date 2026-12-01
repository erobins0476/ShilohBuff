#!/usr/bin/env python3
"""Control the Pico 2 stepper board from the Jetson over USB.

Setup (once):  pip3 install pyserial
Usage:         python3 pico_motor.py 1 up 2.0 300     (motor, direction, inches, rpm)
Or import it:  from pico_motor import Pico
               p = Pico(); p.move(1, "up", 2.0, 300)
"""
import sys
import time
import serial  # pyserial
from serial.tools import list_ports

def find_pico():
    for p in list_ports.comports():
        if p.vid == 0x2E8A:          # Raspberry Pi's USB ID (Pico / Pico 2)
            return p.device
    raise RuntimeError("Pico not found. Is it plugged in, and flashed with stepper_pico?")

PORT = None
INCHES_PER_REV = 0.100  # must match the firmware
MAX_RPM = 600           # must match the firmware


class Pico:
    def __init__(self, port=PORT):
        self.ser = serial.Serial(port or find_pico(), 115200, timeout=0.5)
        time.sleep(2)                  # let the Pico finish starting up
        self.ser.reset_input_buffer()  # throw away its startup messages

    def move(self, motor, direction, inches, rpm):
        """Move one motor and wait until it stops.
        Returns 'done', 'limit', 'stopped', 'fault' or 'error'."""
        if motor not in (1, 2, 3) or direction not in ("up", "down"):
            raise ValueError("motor must be 1-3, direction 'up' or 'down'")
        if not (0 < rpm <= MAX_RPM) or inches <= 0:
            raise ValueError(f"inches must be > 0, rpm 1..{MAX_RPM}")

        # Send nothing else while it moves: any text sent mid-move STOPS the motors.
        self.ser.write(f"move {motor} {direction} {inches:.3f} {rpm:.0f}\n".encode())

        seconds = inches / (rpm / 60 * INCHES_PER_REV)  # expected move time
        deadline = time.time() + seconds * 1.5 + 5
        result = "done"
        try:
            while time.time() < deadline:
                line = self.ser.readline().decode(errors="ignore").strip()
                if not line:
                    continue
                print("pico:", line)
                low = line.lower()
                if low.startswith("err") or "unknown command" in low:
                    return "error"
                if "limit" in low:
                    result = "limit"
                if "fault" in low:
                    result = "fault"
                if "sequence stopped" in low:
                    return "fault" if result == "fault" else "stopped"
                if "sequence complete" in low:
                    return result
        except KeyboardInterrupt:      # Ctrl+C stops the motor too
            self.stop()
            raise
        self.stop()
        return "stopped"               # took too long: stopped it to be safe

    def stop(self):
        self.ser.write(b"x\n")

    def close(self):
        self.ser.close()


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print("usage: python3 pico_motor.py <motor 1-3> <up|down> <inches> <rpm>")
        sys.exit(1)
    p = Pico()
    print("result:", p.move(int(sys.argv[1]), sys.argv[2], float(sys.argv[3]), float(sys.argv[4])))
    p.close()
