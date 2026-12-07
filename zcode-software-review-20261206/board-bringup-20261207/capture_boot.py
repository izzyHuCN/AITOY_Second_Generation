import serial
import sys
import time
from pathlib import Path

PORT = "COM11"
OUT = Path(__file__).with_name("boot_new.log")
seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
s = serial.Serial(PORT, 115200, timeout=0.5)
s.setDTR(False)
s.setRTS(False)
t0 = time.time()
data = bytearray()
while time.time() - t0 < seconds:
    data.extend(s.read(8192))
s.close()
OUT.write_bytes(data)
text = data.decode("utf-8", "replace")
print(text[-8000:])
