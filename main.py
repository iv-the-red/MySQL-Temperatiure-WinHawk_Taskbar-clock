#!/usr/bin/env python3
import sys
import os
import logging
import signal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Lock, Thread

# Add local libs to Python path BEFORE importing external libraries
script_dir = os.path.dirname(os.path.abspath(__file__))
libs_dir = os.path.join(script_dir, 'libs')
LOG_FILE = os.path.join(script_dir, 'output.log')

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[logging.FileHandler(LOG_FILE, mode='w', encoding='utf-8')]
)

# Check for local wheel files and add them to path
local_wheels_loaded = 0
if os.path.exists(libs_dir):
    for file in os.listdir(libs_dir):
        if file.endswith('.whl'):
            sys.path.insert(0, os.path.join(libs_dir, file))
            local_wheels_loaded += 1

#------------------------------#
# STANDARD LIBRARY IMPORTS     #
#------------------------------#
import time
import time as t
from time import sleep
from datetime import datetime
import json

#------------------------------#
# EXTERNAL LIBRARY IMPORTS     #
#------------------------------#
if local_wheels_loaded > 0:
    logging.info("[IMPORT] Loaded %d local wheel files", local_wheels_loaded)
else:
    logging.info("[IMPORT] No local wheels found - using system packages")

try:
    # Using pure Python MySQL connector - no system dependencies needed
    import mysql.connector
    logging.info("[IMPORT] mysql.connector loaded successfully")
except ImportError as e:
    logging.error("[ERROR] Failed to import mysql.connector: %s", e)
    logging.error("[HELP] To make standalone: pip download mysql-connector-python --dest libs/ --no-deps")
    sys.exit(1)

#------------------------#
# BEGGINING OF HOME-MON  #
#------------------------#
site = 'ml:t:'       # site name
node = 'ml'          # node name
type = 't'           # sensor type

ip = os.getenv('DB_HOST', '')
user = os.getenv('DB_USER', '')
parol = os.getenv('DB_PASSWORD', '')
db_name = os.getenv('DB_NAME', '')

if not all((ip, user, parol, db_name)):
    logging.error(
        "[CONFIG] Database credentials missing. Set DB_HOST, DB_USER, "
        "DB_PASSWORD, and DB_NAME before starting the service."
    )
    sys.exit(1)

HTTP_HOST = '0.0.0.0'
HTTP_PORT = 8089

stat='OK'   #default status


class MeasurementStore:
    def __init__(self):
        self._lock = Lock()
        self._data = {
            'sensor': 'out',
            'temperature': '--.-',
            'status': 'NO',
            'updated_at': 'N/A',
        }

    def update(self, sensor, temperature, status, updated_at):
        with self._lock:
            self._data = {
                'sensor': sensor,
                'temperature': temperature,
                'status': status,
                'updated_at': updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            }

    def snapshot(self):
        with self._lock:
            return dict(self._data)


measurement_store = MeasurementStore()

class WeatherRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/', '/weather'):
            self.send_error(404, "Endpoint not found")
            return

        payload = measurement_store.snapshot()
        body = (
            f"Temp:{payload['temperature']}°Cend1"
        )

        encoded = body.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format, *args):
        logging.info("[HTTP] %s - %s", self.address_string(), format % args)


def start_http_server():
    server = ThreadingHTTPServer((HTTP_HOST, HTTP_PORT), WeatherRequestHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logging.info("[HTTP] Serving on %s:%s", HTTP_HOST, HTTP_PORT)
    return server, thread


def stop_http_server(server, thread):
    if server:
        server.shutdown()
        server.server_close()
    if thread:
        thread.join(timeout=5)

def debug_log(message):
    logging.info(message)


def register_signal_handlers(stop_event):
    def handle_signal(signum, _frame):
        logging.info("[SIGNAL] Received signal %s - initiating shutdown", signum)
        stop_event.set()

    for signal_name in ("SIGTERM", "SIGINT"):
        if hasattr(signal, signal_name):
            signal.signal(getattr(signal, signal_name), handle_signal)

def read_temp_from_db(sensor_name):
    global stat
    try:
        connection = mysql.connector.connect(
            host=ip,
            user=user,
            password=parol,
            database=db_name
        )
        cursor = connection.cursor()
        
        # Execute query
        query = "SELECT val, stat FROM results WHERE sens=%s ORDER BY time DESC LIMIT 1"
        cursor.execute(query, (sensor_name,))
        result = cursor.fetchone()
        
        cursor.close()
        connection.close()
        
        if result:
            temp_val, temp_stat = result
            stat = temp_stat + ':'
            debug_log(f"[SQL] {sensor_name} reading OK [TEMP]: {temp_val}C")
            return str(temp_val)
        else:
            stat = 'NO:'
            debug_log(f"[SQL] {sensor_name} reading FAILED - no data")
            return '-.-'
            
    except Exception as e:
        stat = 'NO:'
        debug_log(f"[SQL] {sensor_name} reading FAILED - {str(e)}")
        return '--.-'

pid=os.getpid()
now=datetime.now()
sega=now.strftime("%Y-%m-%d_%H-%M-%S:")
dbt=now.strftime("%Y-%m-%d %H:%M:%S")


#---------------------------#
# MAIN PROGRAM EXECUTION    #
#---------------------------#
def main():
    stop_event = Event()
    register_signal_handlers(stop_event)

    http_server = None
    http_thread = None

    try:
        http_server, http_thread = start_http_server()
    except OSError as exc:
        logging.error("[HTTP] Failed to start server: %s", exc)
        return


    try:
        while not stop_event.is_set():
            debug_log("[LOG] New measurement cycle started")
            
            stat='OK'
            routside=read_temp_from_db('out')
            soutside=stat

            measurement_store.update('out', routside, soutside, datetime.now())

            print(routside)
          
            if stop_event.wait(20):
                break

    except KeyboardInterrupt:
        debug_log("[LOG] Shutdown requested via keyboard interrupt")
        stop_event.set()
    except Exception as exc:
        logging.exception("[ERROR] Unhandled exception encountered: %s", exc)
        stop_event.set()
        raise
    finally:
        debug_log("[LOG] Cleanup complete")
        stop_http_server(http_server, http_thread)
        debug_log("[LOG] Shutdown complete")

if __name__ == "__main__":
    main()
