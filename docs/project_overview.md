# Project Overview

## Title
**IoT-Based Smart Vehicle Security and Monitoring System with Biometric Driver Authentication, Driving Licence Validation and Accident Detection**

## Objectives
1. Authenticate riders locally using the **R307 optical fingerprint sensor** without uploading raw images or biometric templates to the cloud.
2. Validate the matched rider's eligibility against **owner-managed stored driving licence records** (active status, expiry date, motorcycle category compatibility, and vehicle assignment) using a **fail-closed** policy.
3. Demonstrate multi-vehicle management from a single responsive web dashboard (`BIKE-001` physical prototype plus scalable records such as `BIKE-002`, `BIKE-003`).
4. Track live vehicle locations from the **NEO-M8N GPS module** on an interactive OpenStreetMap/Leaflet map while rejecting invalid/zero coordinates.
5. Detect **suspected impacts** using a dedicated **MPU6500** (`WHO_AM_I = 0x70`) accelerometer/gyroscope driver with calibration, confirmation window, cancel button, and cooldown protection.
6. Dispatch SMS notifications through a configurable provider adapter (`mock`, `textbee`, `fast2sms`) without hardcoding credentials.

## Scope & Safety Boundaries
- Built strictly as an **educational tabletop bike prototype**.
- Lock/unlock output on `GP20` drives only a low-voltage LED or small demonstration servo. It is **not** wired to any real motorcycle ignition, immobilizer, starter, or braking circuit.
- Licence verification validates against the owner's stored project database records, not an official government licence database.
- Threshold triggers from MPU6500 represent a **SUSPECTED IMPACT**, not proof of a real-world collision.
