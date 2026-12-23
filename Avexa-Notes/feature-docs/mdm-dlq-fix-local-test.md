# MDM DLQ Fix — Local Test Guide
Branch: `AP-mdm-dlq-requeue-fix` | Ticket: EP1290054_phase1

## Prerequisites

### Docker containers (must be running)
```
docker ps
```
| Container | Ports |
|---|---|
| manah-rabbitmq | 5672 / 15672 |
| manah-mongodb | 51011 |
| manah-mqtt | 1883 |

### Services (start in this order via IntelliJ)

| Service | Repo | Main Class | Working Dir | Port |
|---|---|---|---|---|
| HES | `mnh.ami_metering_hes.api` | `mnh.hes.api.HesServerApplication` | `C:\Guru\Avexa\mnh.ami_metering_hes.api` | 9082 (HTTP) / 8082 (Netty) |
| EDG | `mnh.ami_edge.api` | `mnh.edg.EnterpriseDeviceGatewayApplication` | `C:\Guru\Avexa\mnh.ami_edge.api\edg-app` | 8080 |
| MDM | `mnh.mdm.api` | `mnh.mdm.api.MdmApplication` | `C:\Guru\Avexa\mnh.mdm.api` | 8081 |

> MDM must be on branch `AP-mdm-dlq-requeue-fix`.

---

## Test Steps

### Step 1 — Open RabbitMQ UI
Navigate to: http://localhost:15672  
Login: `guest` / `guest`

### Step 2 — Note current DLQ depth
Queues → `meterdata.queue.dlq` → note **Messages ready** count.

### Step 3 — Publish the poison message
Queues → `meterdata.queue` → scroll to **Publish message**

- Properties: `content_type` = `application/json`
- Payload:

```json
{"meterSerial":"TEST-NOT-REGISTERED-001","messageType":"ENERGY_REGISTER","messageId":"test-dlq-002","correlationId":"test-corr-002","validationresult":{"quality":"VALID","errors":[],"warnings":[]},"payload":{"serial":"TEST-NOT-REGISTERED-001","messageType":"ENERGY_REGISTER","records":[]}}
```

Click **Publish message**.

### Step 4 — Verify

| Check | Expected |
|---|---|
| `meterdata.queue` messages | **0** — consumed, not requeued |
| `meterdata.queue.dlq` messages | **+1** from baseline |
| MDM log | `METER_DATA REJECTED \| unresolvable meter serial \| meter=TEST-NOT-REGISTERED-001` |

---

## What the fix does

Before fix: `MeterDataRabbitListener.receive()` threw `IllegalStateException` for unregistered meters → Spring AMQP requeued the message → infinite loop → disk exhaustion.

After fix: `catch (IllegalStateException)` publishes the message to `meterdata.queue.dlq` and returns normally (ACK). The main queue drains, the DLQ holds the bad message for inspection.

## Key files changed
- `src/main/java/mnh/mdm/api/config/RabbitConfig.java` — added `METERDATA_DLQ` constant + `meterdataDlqQueue()` bean
- `src/main/java/mnh/mdm/api/meterdata/service/MeterDataRabbitListener.java` — added `catch (IllegalStateException)` block
