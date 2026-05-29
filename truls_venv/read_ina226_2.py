import time
import smbus2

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
CURRENT_LSB = 0.001  # 1 mA per bit

CALIBRATION = int(0.00512 / (CURRENT_LSB * SHUNT_OHMS))

# Continuous shunt + bus measurement
CONFIG = 0x4127

bus = smbus2.SMBus(BUS_ID)


def swap16(value):
    return ((value & 0xFF) << 8) | ((value >> 8) & 0xFF)


def read_u16(addr, reg):
    raw = bus.read_word_data(addr, reg)
    return swap16(raw)


def read_s16(addr, reg):
    value = read_u16(addr, reg)
    if value & 0x8000:
        value -= 65536
    return value


def write_u16(addr, reg, value):
    bus.write_word_data(addr, reg, swap16(value))


def setup_ina226(addr):
    write_u16(addr, REG_CONFIG, CONFIG)
    time.sleep(0.05)
    write_u16(addr, REG_CALIBRATION, CALIBRATION)
    time.sleep(0.05)


def read_ina226(addr):
    # Re-write calibration in case device reset
    write_u16(addr, REG_CALIBRATION, CALIBRATION)

    shunt_raw = read_s16(addr, REG_SHUNT_VOLTAGE)
    bus_raw = read_u16(addr, REG_BUS_VOLTAGE)
    current_raw = read_s16(addr, REG_CURRENT)
    power_raw = read_u16(addr, REG_POWER)

    shunt_voltage_v = shunt_raw * 0.0000025
    bus_voltage_v = bus_raw * 0.00125
    current_a = current_raw * CURRENT_LSB
    power_w = power_raw * 25 * CURRENT_LSB

    return {
        "bus_voltage_v": bus_voltage_v,
        "shunt_voltage_v": shunt_voltage_v,
        "current_a": current_a,
        "power_w": power_w,
        "shunt_raw": shunt_raw,
        "bus_raw": bus_raw,
        "current_raw": current_raw,
        "power_raw": power_raw,
    }


print("INA226 reader started")
print("Calibration value:", CALIBRATION)
print("Config value:", hex(CONFIG))
print()

for name, addr in INA226_ADDRESSES.items():
    try:
        setup_ina226(addr)
        print(f"{name}: configured at address {hex(addr)}")
    except Exception as e:
        print(f"{name}: setup error: {e}")

print()

while True:
    print("----- INA226 readings -----")

    for name, addr in INA226_ADDRESSES.items():
        try:
            data = read_ina226(addr)

            print(
                f"{name:13s} "
                f"U_bus={data['bus_voltage_v']:.3f} V, "
                f"U_shunt={data['shunt_voltage_v']:.6f} V, "
                f"I={data['current_a']:.3f} A, "
                f"P={data['power_w']:.3f} W, "
                f"raw_bus={data['bus_raw']}"
            )

        except Exception as e:
            print(f"{name:13s} ERROR: {e}")

    print()
    time.sleep(1)
