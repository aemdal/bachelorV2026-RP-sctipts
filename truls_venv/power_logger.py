import time
import csv
import smbus2
import matplotlib.pyplot as plt
from collections import deque
from datetime import datetime

BUS_ID = 1

INA226_ADDRESSES = {
    "battery": 0x40,
    "camera": 0x41,
    "pi4": 0x44,
    "pico_sensors": 0x45,
}

REG_CONFIG = 0x00
REG_SHUNT_VOLTAGE = 0x01
REG_BUS_VOLTAGE = 0x02
REG_POWER = 0x03
REG_CURRENT = 0x04
REG_CALIBRATION = 0x05

SHUNT_OHMS = 0.1
CURRENT_LSB = 0.001
CALIBRATION = int(0.00512 / (CURRENT_LSB * SHUNT_OHMS))
CONFIG = 0x4127

SAMPLE_INTERVAL = 1.0
WINDOW_SECONDS = 300

csv_name = "power_log_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"

bus = smbus2.SMBus(BUS_ID)


def swap16(value):
    return ((value & 0xFF) << 8) | ((value >> 8) & 0xFF)


def read_u16(addr, reg):
    return swap16(bus.read_word_data(addr, reg))


def read_s16(addr, reg):
    value = read_u16(addr, reg)
    if value & 0x8000:
        value -= 65536
    return value


def write_u16(addr, reg, value):
    bus.write_word_data(addr, reg, swap16(value))


def setup_ina226(addr):
    write_u16(addr, REG_CONFIG, CONFIG)
    time.sleep(0.02)
    write_u16(addr, REG_CALIBRATION, CALIBRATION)
    time.sleep(0.02)


def read_ina226(addr):
    write_u16(addr, REG_CALIBRATION, CALIBRATION)

    shunt_raw = read_s16(addr, REG_SHUNT_VOLTAGE)
    bus_raw = read_u16(addr, REG_BUS_VOLTAGE)
    current_raw = read_s16(addr, REG_CURRENT)
    power_raw = read_u16(addr, REG_POWER)

    return {
        "bus_voltage_v": bus_raw * 0.00125,
        "shunt_voltage_v": shunt_raw * 0.0000025,
        "current_a": current_raw * CURRENT_LSB,
        "power_w": power_raw * 25 * CURRENT_LSB,
    }


for name, addr in INA226_ADDRESSES.items():
    setup_ina226(addr)

channels = list(INA226_ADDRESSES.keys())
max_points = int(WINDOW_SECONDS / SAMPLE_INTERVAL)

t_data = deque(maxlen=max_points)
power_data = {name: deque(maxlen=max_points) for name in channels}

with open(csv_name, "w", newline="") as f:
    writer = csv.writer(f)

    header = ["timestamp_iso", "t_s"]
    for name in channels:
        header += [
            f"{name}_voltage_v",
            f"{name}_current_a",
            f"{name}_power_w",
        ]
    writer.writerow(header)

    plt.ion()
    fig, ax = plt.subplots()
    lines = {}

    for name in channels:
        line, = ax.plot([], [], label=name)
        lines[name] = line

    ax.set_title("Real-time strømforbruk")
    ax.set_xlabel("Tid [s]")
    ax.set_ylabel("Effekt [W]")
    ax.grid(True)
    ax.legend()

    start_time = time.time()

    print("Logger til:", csv_name)
    print("Trykk Ctrl+C for å stoppe.")

    try:
        while True:
            now = time.time()
            t_s = now - start_time
            timestamp = datetime.now().isoformat(timespec="seconds")

            row = [timestamp, round(t_s, 3)]
            readings = {}

            for name, addr in INA226_ADDRESSES.items():
                try:
                    data = read_ina226(addr)
                except Exception:
                    data = {
                        "bus_voltage_v": None,
                        "current_a": None,
                        "power_w": None,
                    }

                readings[name] = data

                row += [
                    data["bus_voltage_v"],
                    data["current_a"],
                    data["power_w"],
                ]

            writer.writerow(row)
            f.flush()

            t_data.append(t_s)

            for name in channels:
                p = readings[name]["power_w"]
                power_data[name].append(p if p is not None else 0)

                lines[name].set_data(list(t_data), list(power_data[name]))

            ax.relim()
            ax.autoscale_view()
            plt.pause(0.01)

            print(
                f"t={t_s:7.1f}s | "
                + " | ".join(
                    f"{name}: {readings[name]['power_w']:.3f} W"
                    if readings[name]["power_w"] is not None
                    else f"{name}: ERR"
                    for name in channels
                )
            )

            time.sleep(SAMPLE_INTERVAL)

    except KeyboardInterrupt:
        print("\nStoppet logging.")
        print("Lagret:", csv_name)
