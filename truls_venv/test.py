import smbus2
import time

bus = smbus2.SMBus(1)
addr = 0x45  # pico_sensors

def swap16(value):
    return ((value & 0xFF) << 8) | ((value >> 8) & 0xFF)

while True:
    raw_word = bus.read_word_data(addr, 0x02)
    raw_swapped = swap16(raw_word)

    print("raw_word:", hex(raw_word), "raw_swapped:", raw_swapped)
    print("bus voltage:", raw_swapped * 0.00125, "V")
    print()
    time.sleep(1)
