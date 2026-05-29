import serial
import json

ser = serial.Serial("/dev/ttyACM0", 115200, timeout=1)

while True:
	line = ser.readline().decode("utf-8", "ignore").strip()
	if not line:
		continue
	try:
		packet = json.loads(line)
		print(packet)
	except json.JSONDecodeError:
		print("Bad line", line)
