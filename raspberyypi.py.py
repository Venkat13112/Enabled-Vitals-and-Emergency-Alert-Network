

"""
BLE → MQTT Bridge (Venkat)
- Discovers/Connects to your Arduino (by BLE name fragment)
- Subscribes to temperature/humidity notifications
- Publishes readings to MQTT
- Listens to MQTT for commands and writes them to Arduino RW characteristic
"""

import asyncio, json, time, struct, queue
from bleak import BleakScanner, BleakClient
import paho.mqtt.client as mqtt

# ---------------- MQTT CONFIG ----------------
MQTT_HOST = "13.54.252.241"
MQTT_PORT = 1883
TOPIC_UP  = "test"          
TOPIC_CMD = "test"      
TOPIC_ACK = "demo"      


# ---------------- BLE CONFIG -----------------
NAME_FRAGMENT = "Venkat"     
BLE_ADDRESS   = None        


TEMP_UUID = "19B10002-E8F2-537E-4F6C-D104768A1214"
HUM_UUID  = "19B10003-E8F2-537E-4F6C-D104768A1214"
RW_UUID   = "19B10001-E8F2-537E-4F6C-D104768A1214"   
READ_PERIOD = 5.0          
RETRY_DELAY = 5.0
PUBLISH_QOS = 0


def b2f(b: bytes) -> float:
    return struct.unpack("<f", bytes(b[:4]))[0]

def trim20(s: str) -> bytes:
    b = s.encode("utf-8")
    return b[:20] if len(b) > 20 else b


# Bridge state
state = {"t": None, "h": None, "last_pub": 0.0}
cmd_q: "queue.Queue[tuple[str,str]]" = queue.Queue()


def translate_cmd(msg: str):
  
    txt = msg.strip()
    if txt:
        return ("rw", txt)
    return None



# ---------------- MQTT client setup ----------------
def make_client():
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pi-bridge")
    except Exception:
        return mqtt.Client(client_id="pi-bridge")

def on_connect(client, userdata, flags, rc, properties=None):
    print(f"Connected to Venkat's MQTT  Subscribing to topic:{TOPIC_CMD}")
    client.subscribe(TOPIC_CMD, qos=0)

def on_message(client, userdata, msg):
    try:
        t = translate_cmd(msg.payload.decode(errors="ignore"))
        if t:
            cmd_q.put(t)
            print(f"{msg.topic} -> '{t[1]}'")
    except Exception as e:
        print("on_message error:", e)

mqttc = make_client()
mqttc.on_connect = on_connect
mqttc.on_message = on_message

def mqtt_connect_blocking():
    while True:
        try:
            mqttc.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
            mqttc.loop_start()
            return
        except Exception as e:
            print("connect failed:", e)
            time.sleep(RETRY_DELAY)

def mqtt_publish():
    if state["t"] is None or state["h"] is None:
        return
    payload = json.dumps({
        "temperature": round(state["t"], 2),
        "humidity":  round(state["h"], 2),
        "TimeStamp": int(time.time())
    })
    mqttc.publish(TOPIC_UP, payload, qos=PUBLISH_QOS, retain=False)
    state["last_pub"] = time.time()
    print("Published from Venkats MQTT:", payload)



# ---------------- BLE helpers ----------------
async def find_addr():
    if BLE_ADDRESS:
        return BLE_ADDRESS
    print("Scanning for Bluetooth devices around...")
    for _ in range(6):
        devs = await BleakScanner.discover(timeout=4.0)
        dev = next((d for d in devs if NAME_FRAGMENT in (d.name or "")), None)
        if dev:
            print(f"Found: {dev.name} ({dev.address})")
            return dev.address
    return None

def notify_temp(_, data: bytearray):
    try:
        state["t"] = b2f(data)
        print(f"Temperature {state['t']:.2f} °C")
        mqtt_publish()
    except Exception as e:
        print("temperature decode:", e)

def notify_hum(_, data: bytearray):
    try:
        state["h"] = b2f(data)
        print(f"Humidity  {state['h']:.2f} %")
        mqtt_publish()
    except Exception as e:
        print("Humidity decode:", e)

async def ble_session(addr: str):
    async with BleakClient(addr) as client:
        print("Bluetooth connected.")

       
        try:
            state["t"] = b2f(await client.read_gatt_char(TEMP_UUID))
            state["h"] = b2f(await client.read_gatt_char(HUM_UUID))
            print(f"Initial  Temperature={state['t']:.2f} Humidity={state['h']:.2f}")
            mqtt_publish()
        except Exception as e:
            print("Initial read failed:", e)

       
        try:
            await client.start_notify(TEMP_UUID, notify_temp)
            await client.start_notify(HUM_UUID, notify_hum)
            print("Subscribed to Venkat's Bluetooth for notifications.")
        except Exception as e:
            print("Notify start failed:", e)

    
        while True:
           
            try:
                while not cmd_q.empty():
                    kind, val = cmd_q.get_nowait()
                    if kind == "rw":
                        payload = trim20(val)
                        await client.write_gatt_char(RW_UUID, payload, response=True)
                        print(f" RW -> '{payload.decode(errors='ignore')}'")
                        mqttc.publish(TOPIC_ACK, payload.decode(errors='ignore'), qos=0)
            except Exception as e:
                print("Bluetooth write error; reconnecting:", e)
                break

     
            try:
                await asyncio.sleep(READ_PERIOD)
                t = b2f(await client.read_gatt_char(TEMP_UUID))
                h = b2f(await client.read_gatt_char(HUM_UUID))
                changed = (t != state["t"]) or (h != state["h"])
                stale   = (time.time() - state["last_pub"] > 30)
                state["t"], state["h"] = t, h
                if changed or stale:
                    print(f"Bluetooth poll T {t:.2f}  H {h:.2f}")
                    mqtt_publish()
            except Exception as e:
                print("Bluetooth error; reconnecting:", e)
                break

# ---------------- Entrypoint ----------------
def main():
    print(f"Venkat's MQTT Sever started-{MQTT_HOST} on port {MQTT_PORT} ")
    mqtt_connect_blocking()
    while True:
        try:
            addr = asyncio.run(find_addr())
            if not addr:
                time.sleep(RETRY_DELAY)
                continue
            asyncio.run(ble_session(addr))
        except KeyboardInterrupt:
            break
        except Exception as e:
            print("session error:", e)
            time.sleep(RETRY_DELAY)
    try:
        mqttc.loop_stop()
        mqttc.disconnect()
    except Exception:
        pass

if _name_ == "_main_":
    main()