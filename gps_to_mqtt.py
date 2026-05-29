import serial
import json
import paho.mqtt.client as mqtt

SERIAL_PORT = "/dev/ttyACM0"
BAUD_RATE = 115200

BROKER_IP = "100.82.60.17"
GPS_TOPIC = "drone/drone-01/gps"
DISTANCE_TOPIC = "drone/drone-01/distance"
RANGE_TRIGGER_TOPIC = "drone/drone-01/rangefinder/trigger"
BEARING_TOPIC = "drone/drone-01/bearing"

ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("MQTT tilkoblet")
        client.subscribe(RANGE_TRIGGER_TOPIC)
        print(f"Abonnerer på {RANGE_TRIGGER_TOPIC}")

def on_message(client, userdata, msg):
    if msg.topic == RANGE_TRIGGER_TOPIC:
        print("Trigger avstandsmåler")
        ser.write(b"MEASURE\n")

mqtt_client = mqtt.Client()
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.connect(BROKER_IP, 1883)
mqtt_client.loop_start()


while True:
    line = ser.readline().decode("utf-8", "ignore").strip()

    if not line:
        continue

    try:
        packet = json.loads(line)

        if packet.get("gps", {}).get("valid", False):
            gps_data = {
                "lat": packet["gps"]["lat"],
                "lon": packet["gps"]["lon"],
                "altitude": packet["gps"].get("altitude", 0),
                "satellites": packet["gps"].get("satellites_in_use", 0),
            }
            mqtt_client.publish(GPS_TOPIC, json.dumps(gps_data))
            print(f"GPS: {gps_data}")

        rangefinder = packet.get("rangefinder", {})
        if rangefinder.get("valid", False):
            distance_data = {
                "distance_m": rangefinder["distance_m"],
            }
            mqtt_client.publish(DISTANCE_TOPIC, json.dumps(distance_data))
            print(f"Avstand: {distance_data}")

        imu = packet.get("imu", {})
        if "yaw" in imu:
            bearing_data = {"bearing": imu["yaw"]}
            mqtt_client.publish(BEARING_TOPIC, json.dumps(bearing_data))
            print(f"Retning: {bearing_data}")

    except json.JSONDecodeError:
        pass
    except KeyError:
        pass