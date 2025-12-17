# Mysql temperature for WinHawk Taskbar Clock Customization mod

Minimal HTTP service that periodically reads the latest temperature value from the `results` table of an MySQL database and exposes it via the built-in Python HTTP server for WinHawk Taskbar Clock Customization mod to use.

## Requirements
- Python 3.10+ on the target device
- `mysql-connector-python` wheel stored in `libs/` or installed system-wide
- Network access to the MySQL instance

## Configuration
Set the following environment variables before starting the script (for example by using a shell script or `.env` loader):

| Variable | Description |
| --- | --- |
| `DB_HOST` | Database hostname or IP address |
| `DB_USER` | Username with read access to `results` |
| `DB_PASSWORD` | Password for the user |
| `DB_NAME` | Target database name |

## Winhawk
You can add this example to your **existing** Winhawk config for the Taskbar Clock Customization mod, which you can find [here](https://windhawk.net/mods/taskbar-clock-customization).

```yaml
  "BottomLine": " %web1%  ☁️  %date% | %time% ", #or something close. the '%web1% is important'
  "TooltipLine": "%web1_full%",
  "WebContentsItems[0].Url": "http://localhost:8089/weather",
  "WebContentsItems[0].BlockStart": "Temp:",
  "WebContentsItems[0].Start": "Temp:",
  "WebContentsItems[0].End": "end1",
  "WebContentsItems[0].MaxLength": 5,
  "WebContentsUpdateInterval": 30,
```

## Usage
1. (Optional) Place any required `.whl` files inside `libs/` so the script can run offline.
2. Export the environment variables from the table above.
3. Start the service:
   ```bash
   python main.py
   ```


The service logs to `output.log` by default. Use the log to diagnose database connectivity or HTTP errors.
