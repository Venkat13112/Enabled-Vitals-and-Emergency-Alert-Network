
#include <ArduinoBLE.h>
#include "DHT.h"

// ---------- DHT11 ----------
#define DHTPIN  2
#define DHTTYPE DHT11
DHT dht(DHTPIN, DHTTYPE);

// ---------- BLE UUIDs ----------
#define SERVICE_UUID    "19B10000-E8F2-537E-4F6C-D104768A1214"
#define TEMP_CHAR_UUID  "19B10002-E8F2-537E-4F6C-D104768A1214"
#define HUM_CHAR_UUID   "19B10003-E8F2-537E-4F6C-D104768A1214"
#define RW_CHAR_UUID    "19B10001-E8F2-537E-4F6C-D104768A1214"  


const int LED_PIN = LED_BUILTIN;
bool ledState = false; 
inline void applyLed() { digitalWrite(LED_PIN, ledState ? HIGH : LOW); }

// ---------- BLE Service & Characteristics ----------
BLEService             svc(SERVICE_UUID);
BLEFloatCharacteristic tempChar(TEMP_CHAR_UUID, BLERead | BLENotify);
BLEFloatCharacteristic humChar (HUM_CHAR_UUID,  BLERead | BLENotify);
BLECharacteristic      rwChar  (RW_CHAR_UUID,   BLERead | BLEWrite, 20);


// ---------- Timing for publish ----------
unsigned long publishInterval = 5000; 
unsigned long lastPublishMs   = 0;

// ---------- Function: read DHT sensor ----------
bool readDHT(float &t, float &h) {
  h = dht.readHumidity();
  t = dht.readTemperature(); // °C
  if (isnan(t) || isnan(h)) {
    delay(200);
    h = dht.readHumidity();
    t = dht.readTemperature();
  }
  return !(isnan(t) || isnan(h));
}

// ---------- Function: blink LED once ----------
void blinkOnce(unsigned long ms = 120) {
  bool prev = ledState;

  digitalWrite(LED_PIN, prev ? LOW : HIGH);
  delay(ms);
  ledState = prev;
  applyLed();
}



// ---------- Setup ----------
void setup() {
  Serial.begin(9600);
  unsigned long t0 = millis();
  while (!Serial && (millis() - t0 < 4000)) { } 

  Serial.println("DHT---->PI------>MQTT");

  pinMode(LED_PIN, OUTPUT);
  ledState = false; applyLed();

  dht.begin();
  Serial.println("DHT started.");

  if (!BLE.begin()) {
    Serial.println("Bluetooth intialization failed");
    while (1) {}
  }
  Serial.println("Bluetooth Intialized");

  BLE.setDeviceName("Venkat");
  BLE.setLocalName ("Venkat");




  // Add service + characteristics
  BLE.setAdvertisedService(svc);
  svc.addCharacteristic(tempChar);
  svc.addCharacteristic(humChar);
  svc.addCharacteristic(rwChar);
  BLE.addService(svc);


    // Initial characteristic values
  tempChar.writeValue(NAN);
  humChar .writeValue(NAN);
  rwChar  .writeValue("READY");

  BLE.advertise(); // start advertising
  Serial.println("Advertising, Transmitting Temperature and Humidity via Bluetooth");
}


// ---------- Loop ----------
void loop() {
  BLE.poll();

  if (rwChar.written()) {
    int len = rwChar.valueLength();
    const uint8_t* buf = rwChar.value();
    String cmd; cmd.reserve(len);
    for (int i = 0; i < len; ++i) cmd += char(buf[i]);
    cmd.trim();

    // normalize
    String up = cmd; up.toUpperCase();
    up.replace(' ', '_'); // "LED ON" -> "LED_ON"

    Serial.print("RW <- '"); Serial.print(cmd); Serial.println("'");


    // LED control
    if (up == "LED_ON" || up == "LED=1" || up == "1" || up == "ON") {
      ledState = true;  applyLed();
      Serial.println("Action: LED ON (latched)");
    }
    else if (up == "LED_OFF" || up == "LED=0" || up == "0" || up == "OFF") {
      ledState = false; applyLed();
      Serial.println("Action: LED OFF (latched)");
    }

      // Blink once
    else if (up == "BLINK") {
      blinkOnce(120);
      Serial.println("Action: BLINK (state restored)");
    }

    // Change interval
    else if (up.startsWith("INT=")) {
      unsigned long v = up.substring(4).toInt();
      if (v >= 500 && v <= 60000) {
        publishInterval = v;
        Serial.print("Action: interval -> "); Serial.print(publishInterval); Serial.println(" ms");
      } else {
        Serial.println("Action: INT out of range (500..60000)");
      }
    }
    else {
      Serial.println("Action: unknown command");
    }
  }

  
  unsigned long now = millis();
  if (now - lastPublishMs >= publishInterval) {
    lastPublishMs = now;

    float t, h;
    if (readDHT(t, h)) {
      tempChar.writeValue(t);
      humChar .writeValue(h);
      Serial.print("Temperature: "); Serial.print(t, 2); Serial.print(" °C");
      Serial.print(" Humidity: ");     Serial.print(h, 2); Serial.println(" %");
    } else {
      Serial.println("DHT read failed");
    }
  }
}