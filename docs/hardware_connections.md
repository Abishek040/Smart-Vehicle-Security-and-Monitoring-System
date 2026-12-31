# Hardware Connections & Pico 2 W Pin Mapping

> **Safety Check Before Power-Up:** Raspberry Pi Pico 2 W GPIOs operate strictly at **3.3 V logic** and are **NOT 5 V tolerant**. Never connect a 5 V TX line or 5 V I2C pull-up directly to any GP pin.

## Pin Mapping Table

| Component | Module Pin | Pico 2 W Pin | Protocol | Signal Direction | Voltage / Protection |
| --- | --- | --- | --- | --- | --- |
| R307 Fingerprint | RX | **GP0** (UART0 TX) | UART0 57600 | Pico → R307 | 3.3 V out (verify R307 accepts 3.3 V high) |
| R307 Fingerprint | TX | **GP1** (UART0 RX) | UART0 57600 | R307 → Pico | **Verify voltage!** If 5 V, use resistor divider (10 kΩ / 20 kΩ) or shifter |
| R307 Fingerprint | VCC / GND | Regulated 5 V (or 3.3 V per board) / GND | Power | — | Check exact R307 datasheet |
| NEO-M8N GPS | RX | **GP8** (UART1 TX) | UART1 9600 | Pico → GPS | 3.3 V logic |
| NEO-M8N GPS | TX | **GP9** (UART1 RX) | UART1 9600 | GPS → Pico | Typically 3.3 V (verify on board) |
| NEO-M8N GPS | VCC / GND | 3.3 V or 5 V per LDO / GND | Power | — | Common GND required |
| MPU6500 IMU | SDA | **GP4** (I2C0 SDA) | I2C0 100 kHz | Bidirectional | 3.3 V (`WHO_AM_I = 0x70`, addr `0x68`/`0x69`) |
| MPU6500 IMU | SCL | **GP5** (I2C0 SCL) | I2C0 100 kHz | Pico → IMU | 3.3 V |
| MPU6500 IMU | VCC / GND / AD0 | 3V3(OUT) / GND / GND | Power/Addr | — | AD0=GND selects `0x68` |
| 16×2 I2C LCD | SDA | **GP4** via **LV1/HV1** shifter | I2C0 100 kHz | Bidirectional | **Shifter required** if PCF8574 pulls up to 5 V! |
| 16×2 I2C LCD | SCL | **GP5** via **LV2/HV2** shifter | I2C0 100 kHz | Pico → LCD | **Shifter required** if PCF8574 pulls up to 5 V! |
| 16×2 I2C LCD | VCC / GND | 5 V regulated / GND | Power | — | Adjust blue contrast pot if boxes are blank |
| Green LED | Anode (+) | **GP14** → 220–330 Ω | GPIO OUT | Pico → LED | Cathode to GND |
| Red LED | Anode (+) | **GP15** → 220–330 Ω | GPIO OUT | Pico → LED | Cathode to GND |
| Active Buzzer | Base of NPN | **GP16** → 1 kΩ → Base | GPIO OUT | Pico → Transistor | Emitter→GND, Collector→Buzzer(−), Buzzer(+)→5 V (or 3.3 V) |
| Button 1 (Trip/End) | Pin A | **GP17** (`PULL_UP`) | GPIO IN | Button → Pico | Pin B to GND (active-low) |
| Button 2 (Confirm/Sim) | Pin A | **GP18** (`PULL_UP`) | GPIO IN | Button → Pico | Pin B to GND (active-low) |
| Button 3 (Cancel) | Pin A | **GP19** (`PULL_UP`) | GPIO IN | Button → Pico | Pin B to GND (active-low) |
| Simulated Lock | Signal / Anode | **GP20** | GPIO / PWM | Pico → Demo Load | LED+resistor OR SG90 signal (external 5 V servo power + common GND). **Demo only!** |

## I2C Address Conflict Check
- MPU6500: `0x68` (AD0 = GND) or `0x69` (AD0 = 3.3 V)
- 16×2 LCD (PCF8574): `0x27` (PCF8574T) or `0x3F` (PCF8574AT)
- No address conflict on I2C0!

## Verifying I2C Bus on MicroPython REPL
```python
from machine import I2C, Pin
i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
print([hex(a) for a in i2c.scan()])   # Expect ['0x27', '0x68']
print(hex(i2c.readfrom_mem(0x68, 0x75, 1)[0]))  # Expect '0x70' for MPU6500!
```
