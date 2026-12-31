# Hardware Components (Bill of Materials)

Verify exact breakout-board voltage and logic-level markings before powering on!

| # | Component | Interface | Supply / Logic Verification Notes |
| --- | --- | --- | --- |
| 1 | Raspberry Pi Pico 2 W (RP2350) | Wi-Fi 2.4 GHz, UART, I2C, GPIO | **3.3 V GPIO logic only — NOT 5 V tolerant** |
| 2 | R307 optical fingerprint sensor | UART0 (`57600 bps`, 8N1) | Check VCC rating (commonly 5 V or 3.3–6 V depending on module). Check TX voltage with a multimeter; use divider/shifter if TX > 3.3 V |
| 3 | NEO-M8N GPS + ceramic active antenna | UART1 (`9600 bps`, 8N1) | Check breakout onboard LDO (many accept 3.3–5 V VCC with 3.3 V UART logic). Place antenna outdoors/near window for fix |
| 4 | **MPU6500** 6-axis IMU | I2C0 (`0x68` or `0x69`) | Must return `WHO_AM_I` (`0x75`) = **`0x70`** (do *not* substitute MPU6050 `0x68`). Power from 3.3 V-compatible rail |
| 5 | 16×2 LCD with PCF8574 I2C backpack | I2C0 (`0x27` or `0x3F`) | **CRITICAL:** Backpacks usually run at 5 V and pull SDA/SCL up to 5 V! Use a bidirectional 3.3 V ↔ 5 V logic-level shifter |
| 6 | Green LED + 220–330 Ω resistor | GPIO output (`GP14`) | Active-high verification / unlock indicator |
| 7 | Red LED + 220–330 Ω resistor | GPIO output (`GP15`) | Active-high rejection / alert indicator |
| 8 | Active buzzer + NPN transistor (2N2222 / S8050) + 1 kΩ resistor | GPIO output (`GP16`) | Do **not** drive buzzer directly from Pico GPIO |
| 9 | 3 × tactile push buttons | Digital IN (`PULL_UP`) | Wired between GPIO (`GP17/18/19`) and GND |
| 10 | Breadboard / prototype PCB | — | Keep I2C wires short (< 15 cm) |
| 11 | Regulated 5 V supply (USB/buck ≥ 2 A) | Power rail | Feeds VBUS, R307 (if 5 V), LCD (5 V), optional servo. Common GND mandatory |
| 12 | Jumper wires, resistors, BSS138 level shifter | — | 4-channel bidirectional I2C/UART level shifter recommended |
| 13 | Simulated lock indicator (LED or small SG90 servo) | `GP20` | **Tabletop demo ONLY** — never connect to real motorcycle electronics |
