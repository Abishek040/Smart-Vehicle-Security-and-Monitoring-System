# System Architecture

## High-Level Block Diagram

```mermaid
flowchart LR
    subgraph Vehicle["Vehicle Node (BIKE-001 Tabletop Prototype)"]
        R307["R307 Fingerprint\n(UART0 GP0/GP1)"]
        GPS["NEO-M8N GPS\n(UART1 GP8/GP9)"]
        MPU["MPU6500 IMU\n(I2C0 GP4/GP5, 0x70)"]
        BTN["3 Push Buttons\n(GP17/18/19)"]
        PICO["Raspberry Pi Pico 2 W\n(MicroPython)"]
        LCD["16x2 I2C LCD\n(0x27/0x3F via Shifter)"]
        IND["Green/Red LEDs\nBuzzer (NPN)\nDemo Lock (GP20)"]

        R307 --> PICO
        GPS --> PICO
        MPU --> PICO
        BTN --> PICO
        PICO --> LCD
        PICO --> IND
    end

    subgraph Cloud["Backend & Cloud Layer"]
        API["Python Flask REST API\n(Auth, Licence, Trips, GPS, Events)"]
        DB["SQLite (Local Dev)\n/ Optional Firebase RTDB"]
        SMS["SMS Adapter\n(Mock / Textbee / Fast2SMS)"]
        API --> DB
        API --> SMS
    end

    subgraph Owner["Owner Interface"]
        WEB["Responsive Web Dashboard\n(Leaflet + OpenStreetMap)"]
    end

    PICO -- "HTTPS + X-Device-Token" --> API
    WEB -- "HTTPS Session Cookie" --> API
```

## Authentication & Trip Sequence

```mermaid
sequenceDiagram
    participant Rider
    participant R307 as R307 Sensor
    participant Pico as Pico 2 W
    participant API as Flask API
    participant DB as Database

    Rider->>R307: Places finger
    R307-->>Pico: Local match -> Slot ID (no template sent!)
    Pico->>API: POST /api/device/authentication (slot_id, vehicle_id)
    API->>DB: Verify mapping + assignment + stored licence expiry/category
    alt Valid & Authorised
        DB-->>API: OK -> Create ACTIVE Trip, Lock=UNLOCKED
        API-->>Pico: 200 authorised=true, session_id
        Pico->>Pico: Green LED ON, Demo Lock UNLOCKED, LCD "DRIVER VERIFIED"
    else Unknown / Expired / Mismatch / Offline
        API-->>Pico: 403 authorised=false (or Fail-Closed on timeout)
        Pico->>Pico: Red LED ON, Reject Beeps, Lock stays LOCKED
    end
```

## Multi-Vehicle Architecture
Every controller authenticates with a unique `DEVICE_ID` and hashed `DEVICE_API_TOKEN` paired 1:1 with a `VEHICLE_ID`. A vehicle is displayed `ONLINE` strictly when its `last_seen` heartbeat timestamp is within `HEARTBEAT_TIMEOUT_SECONDS`.
