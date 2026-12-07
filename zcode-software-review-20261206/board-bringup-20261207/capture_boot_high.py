import serial
import time
from pathlib import Path

s = serial.Serial("COM11", 115200, timeout=0.3)
s.dtr = True
s.rts = True
t0 = time.time()
data = bytearray()
while time.time() - t0 < 120:
    data.extend(s.read(4096))
s.close()
Path(__file__).with_name("boot_high.log").write_bytes(data)
print(data.decode("utf-8", "replace")[-16000:])
