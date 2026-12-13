#!/usr/bin/env python3
"""
dlms_meter_simulator.py

Simulates a DLMS meter connecting to HES on port 8081.
Exercises the full session pipeline:

  TCP connect to port 8081
     |
  AARQ  (Association Request — NONE auth, LN referencing, no ciphering)
     |
  AARE  (Association Response — received from HES)
     |
  GET-request (serial 0.0.96.1.0.255) — received from HES
     |
  GET-response (serial = TEST_METER_001) — sent to HES
     |
  DATA-NOTIFICATION (ENERGY_REGISTER, 1.0.1.8.0.255, 10000 Wh) — sent to HES
     |
  HES publishes to MQTT  ->  EDG parses  ->  RabbitMQ

Usage:
  python dlms_meter_simulator.py

Requirements:
  Python 3.6+  (no external packages needed)

After running, verify:
  HES terminal  :  METER BOUND | serial=TEST_METER_001
  EDG terminal  :  MQTT PUSH RX ... ENERGY_REGISTER
  RabbitMQ UI   :  hes.exchange message-in count increased
"""

import socket
import struct
import time

HOST   = 'localhost'
PORT   = 8081
SERIAL = 'TEST_METER_001'

# 8-byte system title that identifies this simulator ("MNHSIM\x00\x01")
SYSTEM_TITLE = bytes([0x4D, 0x4E, 0x48, 0x53, 0x49, 0x4D, 0x00, 0x01])


# ═══════════════════════════════════════════════════════════════
# DLMS WRAPPER PROTOCOL  (IEC 62056-47)
#
# WPDU layout:
#   [0-1]  0x00 0x01  — version
#   [2-3]  source wPort
#   [4-5]  destination wPort
#   [6-7]  payload length (big-endian)
#   [8..]  APDU
# ═══════════════════════════════════════════════════════════════

def wrap(apdu: bytes, src: int = 0x0010, dst: int = 0x0001) -> bytes:
    return struct.pack('>HHHH', 0x0001, src, dst, len(apdu)) + apdu


def unwrap(frame: bytes) -> bytes:
    length = struct.unpack('>H', frame[6:8])[0]
    return frame[8:8 + length]


def recv_frame(sock: socket.socket) -> bytes:
    header = _recv_exact(sock, 8)
    length = struct.unpack('>H', header[6:8])[0]
    return header + _recv_exact(sock, length)


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = b''
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError('Connection closed by HES')
        buf += chunk
    return buf


# ═══════════════════════════════════════════════════════════════
# AARQ  —  Association Request
#
# LN referencing, NONE authentication, no ciphering.
# Calling-AP-title carries SYSTEM_TITLE (8 bytes).
# ═══════════════════════════════════════════════════════════════

def build_aarq() -> bytes:
    # [1] application-context-name: LN no-cipher  OID 2.16.840.1.114513.1.1
    app_ctx = bytes([
        0xA1, 0x09,
        0x06, 0x07, 0x60, 0x85, 0x74, 0x05, 0x08, 0x01, 0x01
    ])

    # [6] calling-AP-title: 8-byte system title
    calling_title = bytes([0xA6, 0x0A, 0x04, 0x08]) + SYSTEM_TITLE

    # [30] user-information: xDLMS-initiate-request
    #   01       — initiateRequest tag
    #   00 00 00 — optional fields absent
    #   06       — proposed-dlms-version = 6
    #   07 04 00 07 C0 00  — proposed-conformance (BIT STRING)
    #   FF FF    — client-max-receive-pdu-size = 65535
    xdlms = bytes([
        0x01, 0x00, 0x00, 0x00,
        0x06,
        0x07, 0x04, 0x00, 0x07, 0xC0, 0x00,
        0xFF, 0xFF
    ])
    user_info = bytes([0xBE, len(xdlms) + 2, 0x04, len(xdlms)]) + xdlms

    body = app_ctx + calling_title + user_info
    return bytes([0x60, len(body)]) + body


# ═══════════════════════════════════════════════════════════════
# GET-RESPONSE  —  serial number reply  (tag C4 01)
# ═══════════════════════════════════════════════════════════════

def build_get_response_serial(invoke_id: int) -> bytes:
    serial_bytes = SERIAL.encode('ascii')
    return bytes([
        0xC4, 0x01,       # get-response-normal
        invoke_id,
        0x00,             # result = data (success)
        0x0A,             # visible-string
        len(serial_bytes)
    ]) + serial_bytes


# ═══════════════════════════════════════════════════════════════
# DATA-NOTIFICATION  —  ENERGY_REGISTER push  (tag 0x0F)
#
# OBIS  : 1.0.1.8.0.255  (Active Energy Import)
# Value : 10000 Wh  (UINT32)
# ═══════════════════════════════════════════════════════════════

def build_data_notification() -> bytes:
    return bytes([
        0x0F,                                # DATA-NOTIFICATION
        0x00, 0x00, 0x00, 0x01,              # notification identifier
        0x00,                                # datetime = null (absent)
        0x01, 0x01,                          # ARRAY(1 element)
        0x02, 0x02,                          # STRUCTURE(2 elements)
        0x02, 0x02,                          # capture-object STRUCTURE(2 elements)
        0x11, 0x03,                          # UINT8 = 3  (class-id: Register)
        0x09, 0x06,                          # OCTET-STRING 6 bytes  (OBIS)
        0x01, 0x00, 0x01, 0x08, 0x00, 0xFF,  # OBIS: 1.0.1.8.0.255
        0x06, 0x00, 0x00, 0x27, 0x10         # UINT32 = 10000 Wh
    ])


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════

def main():
    print(f'Connecting to HES at {HOST}:{PORT} ...')

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        s.settimeout(10.0)
        print('Connected\n')

        # ── 1. AARQ ──────────────────────────────────────────────────
        aarq = build_aarq()
        s.sendall(wrap(aarq))
        print(f'[TX] AARQ  ({len(aarq)} bytes)')

        # ── 2. AARE ──────────────────────────────────────────────────
        frame = recv_frame(s)
        apdu  = unwrap(frame)
        print(f'[RX] AARE  tag=0x{apdu[0]:02X}  len={len(apdu)}')
        if apdu[0] != 0x61:
            print(f'ERROR: expected AARE (0x61), got 0x{apdu[0]:02X}')
            print('Check HES logs — the AARQ may not have been parsed correctly.')
            return

        # ── 3. GET-request for serial (0.0.96.1.0.255) ───────────────
        frame     = recv_frame(s)
        apdu      = unwrap(frame)
        print(f'[RX] GET-REQUEST  tag=0x{apdu[0]:02X}  invoke=0x{apdu[2]:02X}')
        invoke_id = apdu[2] if len(apdu) > 2 else 0x41

        # ── 4. GET-response with serial ──────────────────────────────
        get_resp = build_get_response_serial(invoke_id)
        s.sendall(wrap(get_resp))
        print(f'[TX] GET-RESPONSE  serial={SERIAL}')

        # ── 5. Drain profile-metadata requests from HES ──────────────
        # After binding the meter HES immediately sends GET-requests for
        # profile capture objects (1.0.99.1.0.255 attr 3 & 4).
        # Drain and ignore them to keep the socket clear.
        print('Draining profile-metadata requests from HES ...')
        s.settimeout(2.0)
        drained = 0
        while True:
            try:
                frame  = recv_frame(s)
                apdu   = unwrap(frame)
                print(f'  [RX] Ignored frame  tag=0x{apdu[0]:02X}')
                drained += 1
            except socket.timeout:
                break
        print(f'  Drained {drained} frame(s)\n')
        s.settimeout(10.0)

        # ── 6. DATA-NOTIFICATION ─────────────────────────────────────
        notif = build_data_notification()
        s.sendall(wrap(notif))
        print(f'[TX] DATA-NOTIFICATION  ({len(notif)} bytes)')
        print('     OBIS  : 1.0.1.8.0.255 (Active Energy Import)')
        print('     Value : 10000 Wh\n')

        # Allow HES time to publish to MQTT and EDG to process
        time.sleep(3)

        print('── Expected log output ──────────────────────────────────')
        print('  HES terminal  :  METER BOUND | serial=TEST_METER_001')
        print('  HES terminal  :  PUSH | SCALAR/EVENT | meter=TEST_METER_001')
        print('  EDG terminal  :  MQTT PUSH RX')
        print('  EDG terminal  :  ENERGY_REGISTER JSON log line')
        print('  RabbitMQ UI   :  hes.exchange message-in count increased')


if __name__ == '__main__':
    main()
