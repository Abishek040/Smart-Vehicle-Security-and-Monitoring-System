# Wiring & Power Distribution Diagram

## System Signal Wiring (ASCII Schematic)

```text
                           +---------------------------+
    R307 Fingerprint       |   Raspberry Pi Pico 2 W   |
    [TX] --(verify 3.3V)-> | GP1 (UART0 RX)            |
    [RX] <---------------- | GP0 (UART0 TX)            |
                           |                           |
    NEO-M8N GPS            |                           |
    [TX] ----------------> | GP9 (UART1 RX)            |
    [RX] <---------------- | GP8 (UART1 TX)            |
                           |                           |
    MPU6500 (3.3V, 0x68)   |                           |
    [SDA] <--------------> | GP4 (I2C0 SDA) --+        |
    [SCL] <--------------- | GP5 (I2C0 SCL) --|--+     |
    [AD0] ---> GND         |                  |  |     |
                           |                  v  v     |
                           |          +---------------+ |
                           |          | BSS138 3.3V<->| |
                           |          |  5V Shifter   | |
                           |          +---------------+ |
                           |             |       |      |
                           |          5V SDA   5V SCL   |
                           |             v       v      |
                           |        [16x2 I2C LCD 0x27] |
                           |                           |
    Green LED --[330R]---< | GP14                      |
    Red LED   --[330R]---< | GP15                      |
                           |                           |
    NPN (2N2222) Buzzer:   |                           |
      Base --[1kR]-------< | GP16                      |
      Coll -> Buzzer (-)   |                           |
      Emit -> GND          |                           |
                           |                           |
    Btn Trip    (GND) ---> | GP17 (internal PULL_UP)   |
    Btn Confirm (GND) ---> | GP18 (internal PULL_UP)   |
    Btn Cancel  (GND) ---> | GP19 (internal PULL_UP)   |
                           |                           |
    Demo Lock LED/SG90 ---<| GP20 (LOW-VOLTAGE ONLY!)  |
                           +---------------------------+
```

## Safe Power Distribution Diagram

```text
  Regulated 5V DC Adapter (≥ 2A)
         │
         ├───► Pico 2 W VBUS (Pin 40) ──► Internal Buck/LDO ──► 3V3(OUT) (Pin 36)
         │                                                           │
         │                                                           ├──► MPU6500 VCC (3.3V)
         │                                                           ├──► BSS138 Shifter LV
         │                                                           └──► (NEO-M8N if 3.3V-only)
         │
         ├───► 16x2 LCD Backpack VCC (5V) & BSS138 Shifter HV
         ├───► R307 VCC (if module specifies 5V)
         ├───► Active Buzzer (+)
         └───► Optional SG90 Demo Servo VCC (add 470 µF decoupling cap across 5V/GND)

  COMMON GROUND: Connect ALL GND pins (Supply, Pico, R307, GPS, MPU6500, LCD, Shifter, NPN Emitter, Servo) together.
```

> **Never** draw servo or high-current module power directly through Pico 2 W `3V3(OUT)` or GPIO pins.
