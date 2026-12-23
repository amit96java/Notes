# HES — Meter Data Flow Guide

> **Who is this for?**
> This document is for new developers joining the Manah AMI Metering team.
> It explains how data travels from a physical electricity meter to our system (HES),
> and what happens at each step — in plain English with examples.

---

## What is HES?

**HES = Head End System**

Think of it as a **translator and gateway**:

```
Electricity Meter  ──TCP──►  HES  ──MQTT──►  EDG / MDM
   (speaks DLMS)               (translates)    (our services)
```

- Meters speak a protocol called **DLMS/COSEM** (an international smart meter standard)
- Our backend services talk via **MQTT** (a messaging protocol)
- HES sits in the middle — it receives encrypted DLMS frames, decrypts them, and publishes the data to MQTT

---

## Big Picture Flow

```
1. Meter connects to HES via TCP (port 8082 locally)
2. Meter sends AARQ  → HES replies AARE  (handshake)
3. HES asks for meter's serial number
4. Meter starts sending data pushes every 40 seconds
5. HES decrypts each frame and publishes to MQTT
6. EDG/MDM picks up from MQTT and processes the data
```

---

## Step-by-Step: What Happens Inside HES

### Step 1 — TCP Connection

When a meter connects, Netty (our TCP server library) fires:

```java
sessionManager.create(ctx.channel());
```

A blank `MeterSession` is created. At this point:
- `meterId = null`  ← we don't know who this is yet
- `systemTitle = null`

**Analogy:** A visitor walks into an office. We hand them a visitor badge but don't know their name yet.

---

### Step 2 — Unwrap the TCP Wrapper

Every DLMS frame is wrapped in an 8-byte header called the **DLMS TCP Wrapper**:

```
Byte 0-1:  00 01       → version
Byte 2-3:  00 01       → source port
Byte 4-5:  00 10       → destination port
Byte 6-7:  00 49       → payload length = 73 bytes
Byte 8+:   [actual DLMS data...]
```

HES strips these 8 bytes to get the real APDU (Application Protocol Data Unit).

**Example from logs:**
```
RX RAW | len=81 | hex=00 01 00 01 00 10 00 49 DB 08 4D 4E 48 36 30 36 30 36 ...
                 |---- wrapper (8 bytes) ----|---- APDU (73 bytes) ----------|
```

---

### Step 3 — Identify the Meter (System Title)

The first byte of the APDU tells us if it's encrypted:
- `0xDB` = GeneralGloCiphering = **encrypted frame**

Every encrypted frame has the **meter's System Title embedded inside it** at bytes 2–9:

```
[DB] [08] [4D 4E 48 36 30 36 30 36] [contentLen] [sc] [frameCounter] [ciphertext]
           |--- System Title --------|
           = "MNH60606" in ASCII
           = this meter's unique hardware ID
```

**What is System Title?**
- It is a **globally unique 8-byte ID** burned into the meter at the factory
- Format: `Manufacturer Code (3 bytes)` + `Meter Serial (5 bytes)`
- Example real meter: `45 45 4F 00 00 13 AF 47` = "EEO" + serial number
- Example simulator: `4D 4E 48 36 30 36 30 36` = first 8 bytes of "MNH60606123"

HES extracts this and **queries MongoDB**:

```java
String stHex = DlmsSecurityUtil.extractSystemTitle(apdu);
// stHex = "4D 4E 48 36 30 36 30 36"

MeterRegistry meter = meterRegistryRepo.findBySystemTitle(stHex);
// MongoDB: db.meter_registry.find({ systemTitle: "4D 4E 48 36 30 36 30 36" })
// Returns: { meterNo: "MNH60606123", blockCipherKey: "3131...", ... }
```

**Why this scales to millions of meters:**
MongoDB has an index on `systemTitle`. Even with 1 million records, this lookup is instant — it doesn't scan every row, it jumps directly to the right record like a dictionary lookup.

> ⚠️ If the meter's system title is NOT in MongoDB → frame is dropped.
> The meter cannot communicate with HES until it is registered in the DB.

---

### Step 4 — Decrypt

Using the keys from MongoDB, HES decrypts the frame:

```
IV (12 bytes) = systemTitle (8 bytes) + frameCounter (4 bytes)

AES-CTR decrypt  (security control = 0x20, encrypt-only)
AES-GCM decrypt  (security control = 0x30, authenticated + encrypted)
```

**Example from logs:**
```
DECRYPT OK | sc=0x20 fc=1 plainLen=57
DECRYPTED  | meter=MNH60606123 | hex=60 37 A1 09 06 07 60 85 74 05 08 01 01 ...
```

After decryption, HES also sets the `meterId` on the session from the registry:

```java
session.setMeterId(meter.getMeterNo());   // "MNH60606123"
```

---

### Step 5 — Parse and Dispatch

HES parses the decrypted bytes to find out what type of message it is, then routes it:

```java
switch (dlms.getType()) {
    case AARQ                   → handshake handling
    case DATA_NOTIFICATION      → meter is pushing data
    case GET_RESPONSE           → meter replied to our GET request
    case GET_RESPONSE_DATABLOCK → large profile data (multi-block)
    case SET_RESPONSE           → meter confirmed our write
    case ACTION_RESPONSE        → meter confirmed our command
}
```

---

## Message Types — What Can a Meter Send?

### 1. AARQ — "Hello, I want to connect"
- **Tag:** `0x60`
- **Direction:** Meter → HES (always the first message)
- **Purpose:** Opens a DLMS session. Like a login request.
- **Contains:** System title, auth mode, password (for LLS auth)
- **HES reply:** AARE (accept or reject)
- **Published to MQTT?** No — this is session management only

**Example log:**
```
AARQ | auth=LLS ciphered=true systemTitle=4D 4E 48 36 30 36 30 36
AUTH LLS | meter=MNH60606123 ok=true
AARE TX  | accepted=true
```

---

### 2. DATA_NOTIFICATION — "Here is my data, unsolicited"
- **Tag:** `0xC2`
- **Direction:** Meter → HES (periodic, no request needed)
- **Purpose:** Meter proactively pushes readings on its own schedule
- **Published to MQTT?** ✅ Yes — this is the **main data flow**

Two subtypes:

| Subtype | Trigger | MQTT Topic |
|---|---|---|
| Scalar / Event | Instantaneous values, tamper events | `hes/raw/push/{meterId}` |
| Profile buffer | Block load / daily load buffer | `hes/raw/profile/{meterId}` |

**Example — simulator pushes every 40 seconds:**
```
PUSH | SCALAR/EVENT | meter=MNH60606123
MQTT TX | topic=hes/raw/push/MNH60606123 | bytes=79
```

> ⚠️ This message type explicitly checks if `meterId` is null:
> ```java
> if (meterId == null) {
>     log.warn("DATA-NOTIFICATION | meterId not bound, dropping");
>     return;
> }
> ```

---

### 3. GET_RESPONSE — "Here is the value you asked for"
- **Tag:** `0xC4`
- **Direction:** Meter → HES (reply to HES-initiated GET request)
- **Purpose:** Returns a single requested value

**Used for:**
- Serial number read (`0.0.96.1.0.255`) — right after AARQ
- Energy readings (`1.0.1.8.0.255` = import energy kWh)
- Voltage (`1.0.32.7.0.255`), Current (`1.0.31.7.0.255`), etc.

**MQTT Topic:** `hes/raw/scalar/{meterId}/{obis}/{requestId}`

**Example:**
```
HES asks: GET 0.0.96.1.0.255 attr 2  (serial number OBIS)
Meter replies: GET_RESPONSE → "MNH60606123"
→ MQTT TX | topic=hes/raw/scalar/MNH60606123/0.0.96.1.0.255
```

---

### 4. GET_RESPONSE_DATABLOCK — "Here is chunk N of large data"
- **Tag:** `0xC4` with block indicator
- **Direction:** Meter → HES (for large profile data)
- **Purpose:** Profile data (30-day block load, daily energy) is too large for one frame

**How it works:**
```
HES requests profile data
Meter sends Block 1 of N   → HES stores chunk, sends ACK
Meter sends Block 2 of N   → HES appends chunk, sends ACK
...
Meter sends Block N (last) → HES assembles all chunks → publishes to MQTT
```

**MQTT Topic:** `hes/raw/profile/{meterId}/{obis}`

**Example:**
```
GET-RESPONSE-DATABLOCK | START  | meter=MNH60606123 block=1 invoke=2
GET-RESPONSE-DATABLOCK | block=2 dataLen=720 last=false
GET-RESPONSE-DATABLOCK | COMPLETE | meter=MNH60606123 totalLen=4320
MQTT TX | topic=hes/raw/profile/MNH60606123/1.0.99.1.0.255 | bytes=4320
```

---

### 5. SET_RESPONSE — "I confirmed your write"
- **Tag:** `0xC5`
- **Direction:** Meter → HES (reply to HES-initiated SET request)
- **Purpose:** Confirms a value was written to the meter

**Example:** HES writes a new clock time → meter replies SET_RESPONSE (success/failure)

**MQTT Topic:** `hes/raw/push/{meterId}/{requestId}`

---

### 6. ACTION_RESPONSE — "I executed your command"
- **Tag:** `0xC7`
- **Direction:** Meter → HES (reply to HES-initiated ACTION)
- **Purpose:** Confirms a method was executed

**Examples:**
- Remote disconnect relay → `ACTION_RESPONSE`
- Remote reconnect relay → `ACTION_RESPONSE`
- Reset billing registers → `ACTION_RESPONSE`

**MQTT Topic:** `hes/raw/push/{meterId}/{requestId}`

---

### 7. AARE — "I accept your connection" (outbound sessions only)
- **Tag:** `0x61`
- **Direction:** Meter → HES (only when HES initiates the connection)
- **Purpose:** Meter's reply to HES-sent AARQ during GET/SET/ACTION commands
- **Published to MQTT?** No — session management only

---

### 8. GLO_ACTION_RESPONSE (0xCF) — HLS security handshake
- Special encrypted action response used only during **HLS (High Level Security)** authentication
- Handled before normal decoding path
- Used to verify GMAC (cryptographic proof from meter)

---

## When is meterId null? (Common Confusion Point)

```
Time ─────────────────────────────────────────────────────────►

TCP connect         AARQ arrives       Serial confirmed
     │                   │                   │
     ▼                   ▼                   ▼
meterId = null    meterId = "MNH60606123"  meterId = "MNH60606123"
                  (set from MongoDB        (re-confirmed from
                   during decrypt)          meter's own reply)
```

**meterId is null in two real situations:**

| Situation | What Happens |
|---|---|
| Meter NOT registered in MongoDB | `decrypt()` fails → frame dropped → meterId never set → ALL messages from this meter are dropped |
| Data arrives before AARQ completes | DATA_NOTIFICATION handler detects null → drops with warning |

**How each handler deals with null meterId:**

```
DATA_NOTIFICATION    → explicit null check → drops, logs warning
GET_RESPONSE         → isMeterIdentified() check → drops
GET_RESPONSE_DATABLOCK → isMeterIdentified() check → drops
SET_RESPONSE         → isMeterIdentified() check → drops
ACTION_RESPONSE      → isMeterIdentified() check → drops
MQTT publish         → final safety net → skips publish, logs warning
```

---

## MQTT Topics — Where Does Data Go?

| Data Type | MQTT Topic | Example |
|---|---|---|
| Scalar push / event | `hes/raw/push/{meterId}` | `hes/raw/push/MNH60606123` |
| Profile buffer push | `hes/raw/profile/{meterId}` | `hes/raw/profile/MNH60606123` |
| Scalar GET response | `hes/raw/scalar/{meterId}/{obis}` | `hes/raw/scalar/MNH60606123/1.0.1.8.0.255` |
| Profile GET response | `hes/raw/profile/{meterId}/{obis}` | `hes/raw/profile/MNH60606123/1.0.99.1.0.255` |
| SET / ACTION result | `hes/raw/push/{meterId}/{requestId}` | `hes/raw/push/MNH60606123/REQ-001` |

**Payload:** Raw decrypted DLMS APDU bytes (binary). EDG decodes this further.

---

## Common OBIS Codes You Will See

OBIS codes are the "addresses" for meter data — like field names for meter readings.

| OBIS Code | What it means |
|---|---|
| `0.0.96.1.0.255` | Meter serial number |
| `1.0.1.8.0.255` | Import active energy (kWh) |
| `1.0.2.8.0.255` | Export active energy (kWh) |
| `1.0.1.7.0.255` | Instantaneous active power (W) |
| `1.0.32.7.0.255` | Voltage phase R (V) |
| `1.0.31.7.0.255` | Current phase R (A) |
| `1.0.99.1.0.255` | Block load profile (15-min intervals) |
| `1.0.99.2.0.255` | Daily load profile (24-hour) |

---

## Key Files to Know

| File | What it does |
|---|---|
| `HesInboundHandler.java` | Main entry point — receives all meter frames, routes them |
| `DlmsSecurityUtil.java` | Encrypt / decrypt DLMS frames (AES-CTR, AES-GCM) |
| `DlmsWrapperCodec.java` | Add / remove the 8-byte TCP wrapper |
| `DlmsDecoder.java` | Parse decrypted bytes → find message type, extract fields |
| `HesMqttPublisher.java` | Publish decrypted payloads to MQTT broker |
| `SessionManager.java` | Track active meter sessions (by systemTitle and meterId) |
| `MeterRegistry.java` | MongoDB document — stores per-meter keys and config |
| `HesServer.java` | Netty TCP server — listens for meter connections |

---

## Quick Reference — Full Flow in One Diagram

```
Meter (physical device)
    │
    │  Encrypted TCP frame
    │  [wrapper][DB][systemTitle][encrypted APDU]
    ▼
HesInboundHandler.channelRead()
    │
    ├─ 1. DlmsWrapperCodec.unwrap()
    │       Strip 8-byte TCP header
    │
    ├─ 2. DlmsSecurityUtil.extractSystemTitle()
    │       Read bytes[2..9] → "4D 4E 48 36 30 36 30 36"
    │
    ├─ 3. MongoDB lookup by systemTitle
    │       → get meterNo, blockCipherKey, authenticationKey
    │       → set session.meterId = "MNH60606123"
    │
    ├─ 4. DlmsSecurityUtil.decrypt()
    │       AES-CTR or AES-GCM using keys from step 3
    │
    ├─ 5. DlmsDecoder.parse()
    │       Identify: AARQ / DATA_NOTIFICATION / GET_RESPONSE / etc.
    │
    └─ 6. Dispatch
            AARQ           → send AARE → request serial → bind meter
            DATA_NOTIFY    → publishRaw() → MQTT hes/raw/push or profile
            GET_RESPONSE   → publishRaw() → MQTT hes/raw/scalar or profile
            SET_RESPONSE   → publishRaw() → MQTT hes/raw/push
            ACTION_RESP    → publishRaw() → MQTT hes/raw/push
                                │
                                ▼
                         MQTT Broker
                                │
                                ▼
                    EDG / MDM downstream services
```

---

*Last updated: December 2026 | Project: Manah AMI Metering — HES API*
