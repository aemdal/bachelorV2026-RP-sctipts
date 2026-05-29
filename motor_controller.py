import RPi.GPIO as GPIO
import paho.mqtt.client as mqtt
import json
import time
import threading
from onvif import ONVIFCamera
import queue

# Oppsett for ONVIF-kamera
WSDL_DIR = "/home/pi4-truls/.local/lib/python3.4/site-packages/wsdl/"

try:
    cam = ONVIFCamera("192.168.50.10", 80, "admin", "system123", wsdl_dir=WSDL_DIR)
    media = cam.create_media_service()
    ptz_onvif = cam.create_ptz_service()
    camera_token = media.GetProfiles()[0].token
    print("ONVIF tilkoblet")
except Exception as e:
    print(f"ONVIF feilet: {e}")
    ptz_onvif = None
    camera_token = None

# Oppsett for GPIO-pinner
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

PAN_PINS = [17, 18, 27, 22]
TILT_PINS = [5, 6, 13, 19]

pan_queue = queue.Queue(maxsize=1)
tilt_queue = queue.Queue(maxsize=1)

for pin in PAN_PINS + TILT_PINS:
    GPIO.setup(pin, GPIO.OUT)
    GPIO.output(pin, GPIO.LOW)

STEP_SEQUENCE = [
    [1, 0, 0, 0],
    [1, 1, 0, 0],
    [0, 1, 0, 0],
    [0, 1, 1, 0],
    [0, 0, 1, 0],
    [0, 0, 1, 1],
    [0, 0, 0, 1],
    [1, 0, 0, 1],
]

# Holder oversikt over moterer som kjører
# pan_lock = threading.Lock()
# tilt_lock = threading.Lock()

def step_motor(pins, steps, delay=0.0015, cleanup=True):
    direction = 1 if steps > 0 else -1
    steps = abs(steps)

    for _ in range(steps):
        for i in range(len(STEP_SEQUENCE)):
            seq_index = i if direction == 1 else (len(STEP_SEQUENCE) - 1 - i)

            for pin_index, pin in enumerate(pins):
                GPIO.output(pin, STEP_SEQUENCE[seq_index][pin_index])

            time.sleep(delay)
    
    if cleanup:
        for pin in pins:
            GPIO.output(pin, GPIO.LOW)

    
def handle_command(command):
    """
    Mottar kommandoer i formatet:
    {
        "axis": "pan" | "tilt",
        "direction": "right" | "left" | "up" | "down",
        "steps": 100,
    }

    For å styre motorene.
    """

    axis = command.get("axis", "")
    direction = command.get("direction", "")
    steps = command.get("steps", 100)

    if axis == "pan":
        print(f"Legger til pan: {direction} {steps} steps")
        try:
            pan_queue.put_nowait((direction, steps))
        except queue.Full:
            print("Pan-køen er full, ignorerer kommando.")
            pass
        
    elif axis == "tilt":
        print(f"Legger til tilt: {direction} {steps} steps")
        try:
            tilt_queue.put_nowait((direction, steps))
        except queue.Full:
            print("Tilt-køen er full, ignorerer kommando.")
            pass
 
    elif axis == "zoom" and ptz_onvif is not None:
        try:
            if direction in ("in", "out"):
                request = ptz_onvif.create_type("ContinuousMove")
                request.ProfileToken = camera_token
                speed = 0.5 if direction == "in" else -0.5
                request.Velocity = {"Zoom": {"x": speed}}
                ptz_onvif.ContinuousMove(request)
                print(f"Zoom: {direction} (starter)")
            elif direction == "stop":
                ptz_onvif.Stop({"ProfileToken": camera_token})
                print("Zoom: stoppet")
        except Exception as e:
            print(f"Zoom feilet: {e}")

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Tilkoblet til MQTT-broker!")
        client.subscribe("drone/drone-01/ptz/command")
    else:
        print(f"Tilkobling feilet: {rc}")

def on_message(client, userdata, msg):
    try:
        command = json.loads(msg.payload.decode())
        received_at = time.time()

        if "sent_at" in command:
            latency_ms = (received_at - command["sent_at"]) * 1000
            print(f"MQTT latency: {latency_ms:.1f} ms")

        handle_command(command)
    
    except json.JSONDecodeError:
        print(f"Ugyldig JSON: {msg.payload}")

def pan_worker():
    print("Pan worker startet")
    while True:
        direction, steps = pan_queue.get()
        print(f"Pan worker kjører: {direction} {steps} steps")
        if direction == "right":
            step_motor(PAN_PINS, steps, cleanup=False)
        elif direction == "left":
            step_motor(PAN_PINS, -steps, cleanup=False)

        if pan_queue.empty():
            time.sleep(0.05)
            if pan_queue.empty():
                for pin in PAN_PINS:
                    GPIO.output(pin, GPIO.LOW)


def tilt_worker():
    print("Tilt worker startet")
    while True:
        direction, steps = tilt_queue.get()
        print(f"Tilt worker kjører: {direction} {steps} steps")
        if direction == "up":
            step_motor(TILT_PINS, -steps, cleanup=False)
        elif direction == "down":
            step_motor(TILT_PINS, steps, cleanup=False)

        if tilt_queue.empty():
            time.sleep(0.05)
            if tilt_queue.empty():
                for pin in TILT_PINS:
                    GPIO.output(pin, GPIO.LOW)


# Setter opp MQTT
BROKER_IP = "100.82.60.17"

client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

print(f"Kobler til MQTT-broker på {BROKER_IP}...")
client.connect(BROKER_IP, 1883)

threading.Thread(target=pan_worker, daemon=True).start()
threading.Thread(target=tilt_worker, daemon=True).start()

try:
    client.loop_forever()
except KeyboardInterrupt:
    print("Avslutter...")
finally:
    GPIO.cleanup()
    




