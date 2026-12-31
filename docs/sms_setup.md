# SMS Gateway Setup Guide

The SMS subsystem (`backend/services/sms_service.py`) uses an adapter pattern configured strictly through environment variables in `.env`. API keys are **never** sent to the browser or Pico firmware.

## Option 1: Mock Mode (Default for Local Development)
```env
SMS_PROVIDER=mock
OWNER_PHONE_NUMBER=+910000000000
```
Records every alert inside the **Notifications** table with status `MOCK_SENT` without external charges.

## Option 2: Textbee API
1. Create a free account on Textbee, link your Android phone as gateway, and copy your API Key & Device ID.
2. Set in `.env`:
```env
SMS_PROVIDER=textbee
SMS_API_KEY=your_textbee_api_key
SMS_DEVICE_ID=your_textbee_device_id
OWNER_PHONE_NUMBER=+91XXXXXXXXXX
TEXTBEE_BASE_URL=https://api.textbee.dev/api/v1
```

## Option 3: Fast2SMS API
1. Sign up on Fast2SMS and retrieve your API authorization key.
2. Set in `.env`:
```env
SMS_PROVIDER=fast2sms
SMS_API_KEY=your_fast2sms_api_key
OWNER_PHONE_NUMBER=+91XXXXXXXXXX
FAST2SMS_ROUTE=q
```

## Delivery Status Semantics
- `MOCK_SENT` — Simulated locally.
- `REQUEST_ACCEPTED` — External API returned HTTP 2xx accepting the send request (**not** guaranteed handset delivery).
- `FAILED` — Missing config, network error, or provider error (see `provider_response`).
- Duplicate protection guarantees at most one successful alert per `event_id`.
