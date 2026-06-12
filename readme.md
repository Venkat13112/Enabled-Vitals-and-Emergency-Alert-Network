# Practical Assignments Submission

This repository contains code for IoT practical assignments, focusing on Arduino Nano 33 IoT with a DHT11 sensor and BLE, and a Python script for bridging BLE notifications to MQTT.

---

## Contents
- **Arduinocode.ino**  
  Arduino sketch for Nano 33 IoT:
  - Reads temperature and humidity from a DHT11 sensor.
  - Publishes readings over BLE (custom service/characteristics).
  - Receives simple text commands over BLE to control an LED (ON, OFF, BLINK).

- **raspberyypi.py.py**  
  Python script running on Raspberry Pi:
  - Connects to the Arduino Nano 33 IoT via BLE using `bleak`.
  - Subscribes to BLE notifications (sensor data).
  - Publishes data to an MQTT broker (`paho-mqtt`).
  - Forwards commands from MQTT to the Arduino via BLE.

---

## How it works
### Arduino side
- `setup()`: initializes BLE service, characteristics, and DHT11 sensor.  
- `loop()`: 
  - Reads temperature & humidity every few seconds.  
  - Notifies BLE subscribers with JSON payload (`{"t":23.2,"h":53.0}`).  
  - Reads incoming commands and updates LED state accordingly.  

### Raspberry Pi side
- **Discovery**: scans for BLE device with name fragment `Venkat`.  
- **Notifications**: parses JSON payload from Arduino and publishes to MQTT (topic configurable).  
- **Commands**: listens on MQTT for LED control commands and writes them back to the Arduino via BLE.  

---

## How to run

### Requirements
**Arduino IDE**
- Libraries: `ArduinoBLE`, `DHT`

**Python (>=3.10)**
```bash

sudo apt update
sudo apt install -y python3-pip bluetooth bluez libglib2.0-dev mosquitto-clients


pip install bleak paho-mqtt


sudo apt install -y python3-bleak python3-paho-mqtt mosquitto-clients

sudo apt install -y mosquitto mosquitto-clients

sudo systemctl enable --now mosquitto

sudo systemctl status mosquitto --no-pager

