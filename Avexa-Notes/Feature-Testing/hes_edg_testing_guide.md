# HES + EDG — Local Testing Guide

> This guide covers how to verify that HES and EDG are working correctly on your local machine.
> Since both apps are event-driven (no REST API), testing uses MQTT and RabbitMQ tools instead of Postman.

---

## Prerequisites — Make sure everything is running

| Service | How to start |
|---|---|
| Docker containers (MongoDB, MQTT, RabbitMQ) | `cd C:\Guru\Avexa\tools` → `docker-compose up -d` |
| HES | `cd C:\Guru\Avexa\mnh.ami_metering_hes.api` → `mvn spring-boot:run "-Dspring-boot.run.profiles=dev"` |
| EDG | `cd C:\Guru\Avexa\mnh.ami_edge.api` → `mvn -pl edg-app spring-boot:run "-Dspring-boot.run.profiles=dev"` |
| Simulator (optional — no real meter needed) | `cd C:\Guru\Avexa\mnh.meter.simulator` → `mvn spring-boot:run "-Dspring-boot.run.profiles=dev"` |

> **Start order matters:** Docker → HES → EDG → Simulator (simulator must connect to HES after HES is ready).

---

## Layer 1 — Health Checks (Start Here)

Open these URLs in your browser. Both must return `"status": "UP"`.

```
http://localhost:8078/actuator/health    ← HES
http://localhost:8079/actuator/health    ← EDG
```

If either returns DOWN or connection refused, the app has not started correctly.

---

## Layer 2 — RabbitMQ Management UI

**URL:** http://localhost:15672  
**Login:** `guest` / `guest`

This is your "inbox viewer" — it shows all messages that EDG has published after processing meter data.

| Where to look | What it tells you |
|---|---|
| **Exchanges** tab → `hes.exchange` | Confirms EDG's output exchange exists |
| **Queues** tab | Shows any bound queues and message counts |

> After injecting a test message (Layer 3), come back here to confirm a message landed on the exchange.

---

## Layer 3 — Meter Simulator (Full End-to-End Without Real Hardware)

The simulator at `C:\Guru\Avexa\mnh.meter.simulator` acts as a real DLMS meter.
It connects to HES over TCP → HES decrypts and publishes to MQTT → EDG processes → RabbitMQ.

### What the simulator does automatically

| Data Type | OBIS | Interval | Status |
|---|---|---|---|
| Instantaneous (voltage, current, power) | 1.0.12.7, 1.0.11.7, 1.0.1.7 | Every 40 seconds | **Active** |
| Energy registers (import/export kWh/kVArh) | 1.0.1.8, 1.0.2.8, 1.0.3.8, 1.0.4.8 | Every 60 seconds | **Active** |
| Block load profile | 1.0.99.1.0.255 | Every 15 min | Commented out in `MeterScheduler.java` |
| Daily load profile | 1.0.99.2.0.255 | Midnight | Commented out in `MeterScheduler.java` |
| Events (tamper, cover open, voltage low) | 0.0.99.98.0.255 | Every 45 sec | Commented out in `MeterScheduler.java` |

### Simulated meter details

| Field | Value |
|---|---|
| Meter serial | `MNH60606123` |
| HES TCP port | `8081` |
| DLMS security | sc=0x20, AES-CTR |
| Encryption key | `31313131313131313131313131313131` |
| Auth mode | LLS, password `12345678` |

### One-time setup — meter must be in MongoDB

The meter `MNH60606123` has already been inserted into the `meter_registry` collection.
If the database is ever wiped or you use a fresh environment, re-insert it with this Python script:

```python
import pymongo, datetime
client = pymongo.MongoClient(
    'mongodb://manahAdmin:manahadmin%40123@localhost:51011/manah-mdm?authSource=admin&tls=false'
)
db = client['manah-mdm']
db['meter_registry'].delete_many({'meterNo': 'MNH60606123'})
db['meter_registry'].insert_one({
    'meterNo':            'MNH60606123',
    'systemTitle':        '4D 4E 48 36 30 36 30 36',
    'authMode':           'LLS',
    'password':           '12345678',
    'blockCipherKey':     '31313131313131313131313131313131',
    'authenticationKey':  '31313131313131313131313131313131',
    'cipheringEnabled':   True,
    'transportMode':      'WRAPPER',
    'status':             'ACTIVE',
    'meterStatus':        'ACTIVE',
    'createdAt':          datetime.datetime.utcnow()
})
client.close()
print('Done')
```

Run with: `python insert_meter.py` (requires `pip install pymongo`)

### Running the simulator from IntelliJ

1. Open project: `C:\Guru\Avexa\mnh.meter.simulator`
2. Run config: main class `mnh.meter.simulator.MeterSimulatorApplication`
3. Active profile: `dev`
4. No other configuration needed — it auto-connects to HES on startup

### What success looks like in the logs

**Simulator log:**
```
Connected to HES 127.0.0.1:8081
AARQ SENT | meter=MNH60606123
ASSOCIATION SUCCESS | meter=MNH60606123
PUSH scheduler started for meter MNH60606123
```

**HES log:**
```
SESSION CREATED | channel=...
DECRYPTED | meter=MNH60606123 plainLen=...
AARQ | auth=LLS ciphered=true
AARE TX | accepted=true
```

**EDG log (after first push, ~40 seconds):**
```
MQTT PUSH RX | meter=MNH60606123
DLMS PARSE | type=INSTANT
RABBIT PUBLISH | key=meterdata.instant
```

### Known fixes applied to the simulator source

> These changes are already committed in the source — no action needed. Recorded here for reference.

| File | What was fixed |
|---|---|
| `core/MeterInstance.java` line 52 | Hardcoded port changed from `4060` to `8081` to match HES |
| `dlms/DlmsSecurityUtil.java` | Frame format fixed: `[DB][stLen][systemTitle][contentLen][sc][fc][ct]` matching HES expectation; switched from AES-GCM 128-bit to AES-CTR (sc=0x20) |

---

## Layer 4 — Inject a Test MQTT Message (Manual — without Simulator)

This simulates what HES does when it receives data from a meter.
EDG subscribes to MQTT, so publishing here triggers the full EDG processing pipeline.

### Step 1 — Open a shell inside the MQTT Docker container

```
docker exec -it manah-mqtt sh
```

### Step 2 — Publish a test message to EDG

```
mosquitto_pub -h localhost -p 1883 -t "hes/raw/push/TEST_METER_001" -m "test" -q 1
```

```
printf '\x0f\x00\x00\x00\x01\x09\x0c\x07\xea\x0c\x08\x01\x0b\x27\x31\x00\x00\x00\x80\x01\x01\x02\x02\x02\x02\x11\x03\x09\x06\x01\x00\x01\x08\x00\xff\x06\x00\x00\x27\x10' | mosquitto_pub -h localhost -p 1883 -t "hes/raw/push/TEST_METER_001" --stdin-file -q 1

```

### Step 3 — Watch EDG logs

In EDG's terminal, you should see:

```
MQTT PUSH RX
Meter     : TEST_METER_001
...
DLMS RX | meter=TEST_METER_001 | len=4
```

> EDG will log a parse error (since `"test"` is not real DLMS binary) but this proves the MQTT → EDG pipeline is alive.
> A real meter payload would continue through parsing → RabbitMQ publish.

---

## Layer 5 — Verify HES TCP Server (Meter Connection Port)

HES listens for meter TCP connections on **port 8081**.
Run this in your Windows terminal to confirm it is open:

```
netstat -an | findstr "8081"
```

Expected output includes `LISTENING` on port 8081.
This is the port where a real meter or DLMS simulator would connect.

---

## Layer 6 — MQTT Explorer (Recommended GUI Tool)

**MQTT Explorer** is the Postman equivalent for MQTT — it lets you subscribe, publish, and inspect all topics visually.

Download: https://mqtt-explorer.com (free)

**Connect settings:**
- Host: `localhost`
- Port: `1883`
- No authentication needed (local Docker setup)

### What to do in MQTT Explorer

| Action | Purpose |
|---|---|
| Subscribe to `hes/raw/#` | Watch everything HES publishes to EDG |
| Subscribe to `hes/cmd/#` | Watch commands going TO HES (from MDM) |
| Publish to `hes/raw/push/METER001` | Manually trigger EDG processing |
| Publish to `hes/cmd/get` with JSON | Manually send a command to HES |

### Sample command payload to send HES a GET request

Publish this JSON to topic `hes/cmd/get`:

```json
{
  "meterId": "TEST_METER_001",
  "requestId": "REQ-TEST-001",
  "operation": "GET",
  "classId": 3,
  "attributeId": 2,
  "obis": "1.0.1.8.0.255"
}
```

HES will attempt to find an active session for `TEST_METER_001` and send the GET command to the meter.
Since no real meter is connected, it will log a session-not-found or outbound connect failure — which is the expected behaviour without a simulator.

---

## End-to-End Test Checklist

### Option A — with Simulator (recommended while no real meter is available)

Run through these in order. Each step builds on the previous.

```
[ ] 1. http://localhost:8078/actuator/health  →  "status": "UP"  (HES)
[ ] 2. http://localhost:8079/actuator/health  →  "status": "UP"  (EDG)
[ ] 3. http://localhost:15672  →  RabbitMQ UI loads, hes.exchange visible in Exchanges tab
[ ] 4. Start simulator (IntelliJ, profile=dev)
           →  simulator log: "ASSOCIATION SUCCESS | meter=MNH60606123"
           →  HES log: "AARE TX | accepted=true"
[ ] 5. Wait ~40 seconds for first instantaneous push
           →  HES log: "MQTT PUBLISH | topic=hes/raw/push/MNH60606123/..."
           →  EDG log: "MQTT PUSH RX | meter=MNH60606123"
           →  EDG log: "RABBIT PUBLISH | key=meterdata.instant"
[ ] 6. RabbitMQ UI → hes.exchange → message-in count increased
[ ] 7. Wait ~60 seconds for energy register push
           →  EDG log: "RABBIT PUBLISH | key=meterdata.energy_register"
```

### Option B — Manual MQTT injection (no simulator)

```
[ ] 1. http://localhost:8078/actuator/health  →  "status": "UP"
[ ] 2. http://localhost:8079/actuator/health  →  "status": "UP"
[ ] 3. http://localhost:15672  →  RabbitMQ UI loads, hes.exchange visible in Exchanges tab
[ ] 4. MQTT Explorer connects to localhost:1883  →  topics panel loads
[ ] 5. Publish to hes/raw/push/METER001
           →  EDG logs show "MQTT PUSH RX" with meter=METER001
[ ] 6. RabbitMQ UI → hes.exchange → shows message-in count increased
```

---

## Quick Reference — Ports

| Service | Port | Purpose |
|---|---|---|
| HES Spring Boot | 8078 | Actuator / health |
| HES Netty TCP | 8081 | Meter/simulator TCP connections (DLMS) |
| EDG Spring Boot | 8079 | Actuator / health |
| Simulator Spring Boot | 4059 | Simulator's own HTTP port (not used for DLMS) |
| MQTT (Mosquitto) | 1883 | HES publishes, EDG subscribes |
| RabbitMQ | 5672 | EDG publishes processed meter data |
| RabbitMQ UI | 15672 | Management console (browser) |
| MongoDB | 51011 | Meter data + audit storage |

## Quick Reference — Project Locations

| Application | Path |
|---|---|
| HES | `C:\Guru\Avexa\mnh.ami_metering_hes.api` |
| EDG | `C:\Guru\Avexa\mnh.ami_edge.api` |
| Simulator | `C:\Guru\Avexa\mnh.meter.simulator` |
