# EDG Local Setup — Enterprise Device Gateway

## Prerequisites (Docker services)

```
cd C:\Guru\Avexa\tools
docker-compose up -d
```

This starts:
- MongoDB on `localhost:51011`
- MQTT (Mosquitto) on `localhost:1883`
- RabbitMQ on `localhost:5672` (management UI: `localhost:15672`)

---

## One-time config files (SupportService reads these at startup)

The app uses `mnh.pojos.service.SupportService` to read ports and URLs from local flat files.
On Windows, the path `/home/web-runtime/...` resolves to `C:\home\web-runtime\...`.

### Create the directories:
```
mkdir C:\home\web-runtime\configs\mnh.configuration.api\ports
mkdir C:\home\web-runtime\configs\mnh.configuration.api\urls
```

### File: `C:\home\web-runtime\configs\mnh.configuration.api\ports\ports.config`
```
edg=8079
hes_ports=8078
```

### File: `C:\home\web-runtime\configs\mnh.configuration.api\urls\urls.config`
```
mqtt_broker_url=tcp://localhost:1883
mongoBaseUri=mongodb://manahAdmin:manahadmin%40123@localhost:51011
```

---

## application-dev.properties changes (local dev overrides)

File: `edg-app\src\main\resources\application-dev.properties`

Change these properties for local dev (remote dev server uses TLS which is not available locally):

| Property | Old value | New value |
|---|---|---|
| `spring.data.mongodb.uri` | `...mongomanahdev.avexa.net:51011...tls=true...` | `mongodb://manahAdmin:manahadmin%40123@localhost:51011/manah-mdm?authSource=admin&connectTimeoutMS=30000&socketTimeoutMS=60000&serverSelectionTimeoutMS=30000&maxPoolSize=50` |
| `audit.mongo-uri` | `...mongomanahdev.avexa.net:51011...tls=true` | `mongodb://manahAdmin:manahadmin%40123@localhost:51011/?authSource=admin` |
| `mongoProperty` | ` ` (empty) | `manah-mdm?authSource=admin` |

> Note: `mongoProperty` must be set because `MongoConfig` builds the URI as `mongoBaseUri + "/" + mongoProperty`.

---

## Run the app

```
cd C:\Guru\Avexa\mnh.ami_edge.api
mvn -pl edg-app spring-boot:run "-Dspring-boot.run.profiles=dev"

```

App starts on **port 8079** in ~17 seconds.

Actuator health check: http://localhost:8079/actuator/health

> **PowerShell note:** The `-D` flag must be quoted in PowerShell (`"-Dspring-boot.run.profiles=dev"`).
> Without quotes, PowerShell splits the argument at the first dot and Maven fails with
> `Unknown lifecycle phase '.run.profiles=dev'`. CMD does not have this issue.

---

## Module breakdown

| Module | Role |
|---|---|
| `edg-common` | Shared config, MongoDB models/repos, MQTT config, `ServerCustomizer` |
| `edg-dlms` | DLMS protocol parser (scalar, profile, OBIS catalog) |
| `edg-ingest` | MQTT listeners, `DlmsInboundService`, `IngestRoutingService`, RabbitMQ publisher |
| `edg-app` | Spring Boot entry point (`EnterpriseDeviceGatewayApplication`) |

---

## HES ↔ EDG Communication Flow

### Forward path — Meter data (Meter → HES → EDG → MDM)

```
METER (physical device)
    │  TCP/IP — DLMS over Netty (port 4059)
    ▼
┌─────────────────────────────────────────────┐
│              HES  (port 8078)               │
│  - Netty TCP server receives raw DLMS       │
│  - Decrypts frames (AES / HLS / LLS)        │
│  - HesMqttPublisher publishes to MQTT       │
└─────────────────┬───────────────────────────┘
                  │  MQTT  (Mosquitto, port 1883)
       ┌──────────┴──────────────────────┐
       │  hes/raw/push/{meterId}         │  ← scalar / event push
       │  hes/raw/profile/{meterId}/...  │  ← block load / daily load
       │  hes/raw/scalar/{meterId}/...   │  ← on-demand GET responses
       └──────────┬──────────────────────┘
                  ▼
┌─────────────────────────────────────────────┐
│              EDG  (port 8079)               │
│  - HesMqttListener        (push/scalar)     │
│  - HesProfileMqttListener (profile)         │
│  - DlmsInboundService     parses DLMS       │
│  - IngestRoutingService   classifies msgs   │
│  - RabbitPublisher        routes to MQ      │
└─────────────────┬───────────────────────────┘
                  │  RabbitMQ  (port 5672)
                  │  Exchange: hes.exchange
       ┌──────────┴──────────────────────────────┐
       │  meterdata.instant                      │
       │  meterdata.block_load                   │
       │  meterdata.daily_load                   │
       │  meterdata.billing                      │
       │  meterdata.energy_register              │
       │  meterdata.heartbeat                    │
       │  meterdata.capture_object               │
       │  eventhub.event / eventhub.alarm        │
       └──────────┬──────────────────────────────┘
                  ▼
        MDM / Event Hub (downstream consumers)
```

### Reverse path — Commands (MDM → HES → Meter)

MDM publishes a command JSON to MQTT (`hes/cmd/#`).  
HES `HesCommandListener` receives it, looks up the meter's active TCP session (`SessionManager`),
builds and encrypts the DLMS APDU (GET / SET / ACTION), and sends it over TCP to the meter.  
The meter's response travels back through HES → `hes/raw/scalar/{meterId}/{obis}/{requestId}` → EDG → RabbitMQ, with the original `requestId` so MDM can correlate request and response.

### MQTT topic summary

| Topic (HES publishes) | EDG listener | Triggered by |
|---|---|---|
| `hes/raw/push/{meterId}` | `HesMqttListener` | Meter push (HEARTBEAT, INSTANT, EVENT, BILLING) |
| `hes/raw/scalar/{meterId}/{obis}/{requestId}` | `HesMqttListener` | On-demand GET response from meter |
| `hes/raw/profile/{meterId}/{obis}` | `HesProfileMqttListener` | Block load / daily load profile data |

### RabbitMQ routing key logic (EDG → downstream)

| Message type | Routing key |
|---|---|
| INSTANT, ENERGY_REGISTER, BILLING | `meterdata.*` |
| BLOCK_LOAD, DAILY_LOAD | `meterdata.block_load` / `meterdata.daily_load` |
| HEARTBEAT | `meterdata.heartbeat` |
| CAPTURE_OBJECT | `meterdata.capture_object` |
| EVENT, ALARM, TAMPER, POWER_FAIL | `eventhub.*` |
