# Operational Runbook

## Service Verification

- **CLI Health Probe:** `python main.py --health`
- **Offline Demo Pipeline:** `python main.py --demo --synthetic`
- **HTTP Health Endpoint:** `GET /health` -> expects HTTP `200` with `{"status": "ok"}`

## Incident Troubleshooting

### Missing Input Dataset (`Online Retail Data.csv`)
- **Symptom:** Custom `--csv` path fails with `404` or `FileNotFoundError`.
- **Action:** Omit `--csv` or pass `--synthetic` (or set `DEFAULT_SYNTHETIC_ROWS` in environment) to use the built-in deterministic offline retail stream.

### High Filtered Row Ratio in ETL
- **Symptom:** Clean row count drops sharply during `/analyze`.
- **Action:** Inspect cancelled invoices (`order_id` starting with `C`), `TEST` product codes, missing `customer_id`, or `quantity <= 0` / `unit_price <= 0` distributions returned in `etl_stats`.
