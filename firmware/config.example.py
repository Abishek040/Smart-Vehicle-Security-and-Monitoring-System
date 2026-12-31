# =============================================================================
# Raspberry Pi Pico 2 W — Smart Vehicle Firmware Configuration Template
# Copy this file to `config.py` on the Pico 2 W and fill in your credentials.
# NEVER commit `config.py` with real Wi-Fi passwords or API tokens to Git.
# =============================================================================

# Runtime mode: "HARDWARE" or "SIMULATION"
MODE = "HARDWARE"

# Unique vehicle & device identifiers (match backend registration)
DEVICE_ID = "PICO-BIKE-001"
VEHICLE_ID = "BIKE-001"
FIRMWARE_VERSION = "1.0.0-pico2w"

# Wi-Fi credentials (2.4 GHz required for Pico 2 W CYW43439)
WIFI_SSID = "YOUR_WIFI_SSID"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"
WIFI_CONNECT_TIMEOUT_S = 15

# Flask Backend REST API endpoint (use HTTPS in cloud deployment)
API_BASE_URL = "http://192.168.1.100:5000"
DEVICE_API_TOKEN = "PASTE_DEVICE_TOKEN_FROM_DASHBOARD_HERE"
HTTP_TIMEOUT_S = 6

# Pin Mapping (Raspberry Pi Pico 2 W — 3.3 V GPIO logic)
# UART0: R307 Fingerprint Sensor
FP_UART_ID = 0
FP_TX_PIN = 0
FP_RX_PIN = 1
FP_BAUDRATE = 57600

# UART1: NEO-M8N GPS Module
GPS_UART_ID = 1
GPS_TX_PIN = 8
GPS_RX_PIN = 9
GPS_BAUDRATE = 9600

# I2C0: MPU6500 IMU + 16x2 I2C LCD (use logic-level shifter if LCD backpack is 5V!)
I2C_ID = 0
I2C_SDA_PIN = 4
I2C_SCL_PIN = 5
I2C_FREQ = 100000
MPU6500_ADDR = 0x68       # 0x68 when AD0=GND, 0x69 when AD0=3.3V
LCD_I2C_ADDR = 0x27       # Common PCF8574 addresses: 0x27 or 0x3F
LCD_COLS = 16
LCD_ROWS = 2

# Status Indicators & Inputs
LED_GREEN_PIN = 14
LED_RED_PIN = 15
BUZZER_PIN = 16           # Drives NPN transistor base through resistor (NOT direct buzzer)
BTN_TRIP_PIN = 17         # Active-low push button: select / end demo trip
BTN_CONFIRM_PIN = 18      # Active-low push button: confirm suspected impact / simulate event
BTN_CANCEL_PIN = 19       # Active-low push button: cancel suspected impact alert

# Simulated Tabletop Lock Output ONLY (NEVER connect to real vehicle ignition!)
LOCK_OUTPUT_PIN = 20
LOCK_OUTPUT_MODE = "LED"  # "LED" or "SERVO"
SERVO_LOCKED_DUTY = 1638  # ~0 deg at 50 Hz (16-bit duty)
SERVO_UNLOCKED_DUTY = 4915  # ~90 deg at 50 Hz

# Timing & Detection Parameters
HEARTBEAT_INTERVAL_S = 15
COMMAND_POLL_INTERVAL_S = 10
GPS_REPORT_INTERVAL_S = 5
MPU_SAMPLE_INTERVAL_MS = 100
IMPACT_ACCEL_THRESHOLD_G = 3.0
IMPACT_GYRO_THRESHOLD_DPS = 250.0
EVENT_CONFIRM_WINDOW_S = 15
EVENT_COOLDOWN_S = 60

# Hardware Watchdog (milliseconds, max ~8388 ms on RP2040/RP2350)
ENABLE_WATCHDOG = False
WATCHDOG_TIMEOUT_MS = 8000

# Local Offline Event Buffer
EVENT_BUFFER_FILE = "event_buffer.jsonl"
MAX_BUFFERED_EVENTS = 25
