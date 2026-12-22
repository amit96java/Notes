# HES + EDG + MDM — Local Testing Guide (IntelliJ)
Updated: 2026-12-22 | Reflects ports.config changes made this session.

---

## Prerequisites

### Docker containers (must be running)

```
docker ps
```

| Container | Ports | Purpose |
|---|---|---|
| manah-rabbitmq | 5672 / 15672 | Message broker |
| manah-mongodb | 51011 | Meter data + audit storage |
| manah-mqtt | 1883 | MQTT broker |

Start if not running:
```
cd C:\Guru\Avexa\tools
docker-compose up -d
```

### Local config files required

Each service has an `application-local.properties` that overrides MongoDB to `localhost:51011` (no TLS).
These files are gitignored — do not commit them.

| Service | Local properties path |
|---|---|
| HES | `C:\Guru\Avexa\mnh.ami_metering_hes.api\src\main\resources\application-local.properties` |
| EDG | `C:\Guru\Avexa\mnh.ami_edge.api\edg-app\src\main\resources\application-local.properties` |
| MDM | `C:\Guru\Avexa\mnh.mdm.api\src\main\resources\application-local.properties` |

---

## IntelliJ Run Configurations

Start services in this order: **HES → EDG → MDM**

### HES
| Field | Value |
|---|---|
| Main class | `mnh.hes.api.HesServerApplication` |
| Working directory | `C:\Guru\Avexa\mnh.ami_metering_hes.api` |
| Module classpath | `mnh.ami_metering_hes.api` |

### EDG
| Field | Value |
|---|---|
| Main class | `mnh.edg.EnterpriseDeviceGatewayApplication` |
| Working directory | `C:\Guru\Avexa\mnh.ami_edge.api\edg-app` |
| Module classpath | `mnh.ami_edge.api.edg-app` |

### MDM
| Field | Value |
|---|---|
| Main class | `mnh.mdm.api.MdmApplication` |
| Working directory | `C:\Guru\Avexa\mnh.mdm.api` |
| Module classpath | `mnh.mdm.api` |
| Branch | `AP-mdm-dlq-requeue-fix` (for DLQ fix testing) |

---

## Port Reference

| Service | Port | Purpose |
|---|---|---|
| HES Tomcat (HTTP) | **9082** | Actuator / health (`hes=9082` in ports.config) |
| HES Netty TCP | **8082** | Meter/simulator TCP connections — DLMS protocol (`hes_ports=8082`) |
| EDG Tomcat (HTTP) | **8080** | Actuator / health |
| MDM Tomcat (HTTP) | **8081** | REST API (`/mdm`) |
| MQTT | 1883 | HES publishes, EDG + MDM subscribe |
| RabbitMQ AMQP | 5672 | EDG → MDM message flow |
| RabbitMQ UI | 15672 | Browser management console |
| MongoDB | 51011 | All services |

> **Note:** `hes=9082` was changed from `8082` to avoid Tomcat/Netty port conflict on the same host.
> File: `C:\home\web-runtime\configs\mnh.configuration.api\ports\ports.config`

---

## Layer 1 — Health Checks

```
http://localhost:9082/actuator/health    ← HES
http://localhost:8080/actuator/health    ← EDG
http://localhost:8081/mdm/actuator/health    ← MDM
```

All must return `"status": "UP"`.

---

## Layer 2 — RabbitMQ Management UI

**URL:** http://localhost:15672  
**Login:** `guest` / `guest`

### Queues to check after MDM starts

| Queue | Expected | Consumers |
|---|---|---|
| `meterdata.queue` | 0 messages | 1 (MDM listener) |
| `meterdata.queue.dlq` | 0 messages (baseline) | 0 |

### View messages in a queue (without consuming)

1. Queues tab → click the queue name
2. Scroll to **Get messages**
3. Set **Ack Mode** = `Nack message requeue true` ← peek, does not remove the message
4. Set **Messages** = `1`
5. Click **Get Message(s)**

> Using `Ack` mode will permanently remove the message from the queue.

---

## Layer 3 — DLQ Fix Test (EP1290054_phase1)

Tests that an unregistered meter message is routed to DLQ instead of looping.

### Step 1 — Note baseline DLQ depth
Queues → `meterdata.queue.dlq` → note **Messages ready** count.

### Step 2 — Publish the poison message
Queues → `meterdata.queue` → scroll to **Publish message**

Properties: `content_type` = `application/json`

Payload:
```json
{"meterSerial":"TEST-NOT-REGISTERED-001","messageType":"ENERGY_REGISTER","messageId":"test-dlq-002","correlationId":"test-corr-002","validationresult":{"quality":"VALID","errors":[],"warnings":[]},"payload":{"serial":"TEST-NOT-REGISTERED-001","messageType":"ENERGY_REGISTER","records":[]}}
```

Click **Publish message**.

### Step 3 — Verify

| Check | Expected |
|---|---|
| `meterdata.queue` messages | **0** — consumed, not requeued |
| `meterdata.queue.dlq` messages | **+1** from baseline |
| MDM log | `METER_DATA REJECTED \| unresolvable meter serial \| meter=TEST-NOT-REGISTERED-001 type=ENERGY_REGISTER` |

> `HEARTBEAT` message type will NOT trigger the fix — it does not call `resolveBySerial`. Use `ENERGY_REGISTER`.

---

## Layer 4 — Meter Simulator (Full End-to-End)

The simulator acts as a real DLMS meter. It connects to HES Netty on port **8082**.

### IntelliJ run config
| Field | Value |
|---|---|
| Main class | `mnh.meter.simulator.MeterSimulatorApplication` |
| Working directory | `C:\Guru\Avexa\mnh.meter.simulator` |

> The simulator dev config has `hes.ports=8081` which is stale — it should be `8082`.
> Create `application-local.properties` in the simulator with `hes.ports=8082` before running.

### Simulator local properties
File: `C:\Guru\Avexa\mnh.meter.simulator\src\main\resources\application-local.properties`
```properties
hes.host=127.0.0.1
hes.ports=8082
spring.data.mongodb.uri=mongodb://manahAdmin:manahadmin%40123@localhost:51011/manah-mdm?authSource=admin
```

### One-time setup — meter must exist in MongoDB

The simulator uses meter `MNH60606123`. Run this Python script if the DB is fresh:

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

### Success indicators

**Simulator log:**
```
Connected to HES 127.0.0.1:8082
AARQ SENT | meter=MNH60606123
ASSOCIATION SUCCESS | meter=MNH60606123
```

**HES log:**
```
SESSION CREATED | channel=...
AARE TX | accepted=true
```

**EDG log (~40 seconds after simulator starts):**
```
MQTT PUSH RX | meter=MNH60606123
RABBIT PUBLISH | key=meterdata.instant
```

**MDM log (registered meter → no DLQ):**
```
METER_DATA ACCEPTED | meter=MNH60606123
```

---

## Layer 5 — Manual MQTT Injection (without Simulator)

```
docker exec -it manah-mqtt sh
mosquitto_pub -h localhost -p 1883 -t "hes/raw/push/TEST_METER_001" -m "test" -q 1
```

EDG will log a parse error (not real DLMS binary) but confirms the MQTT → EDG pipeline is alive.

---

## End-to-End Checklist

```
[ ] 1. docker ps — all 3 containers running
[ ] 2. HES started — Tomcat on 9082, Netty on 8082, MongoDB + MQTT connected
[ ] 3. EDG started — Tomcat on 8080, MongoDB + RabbitMQ + MQTT connected
[ ] 4. MDM started — Tomcat on 8081, meterdata.queue consumer active
[ ] 5. RabbitMQ UI — meterdata.queue has 1 consumer
[ ] 6. Publish poison message → meterdata.queue depth = 0, DLQ depth +1
[ ] 7. MDM log shows METER_DATA REJECTED
```
