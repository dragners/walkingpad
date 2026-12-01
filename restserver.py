from contextlib import asynccontextmanager
from functools import wraps
from threading import Lock, Thread

from flask import Flask, request, jsonify, render_template
from ph4_walkingpad import pad
from ph4_walkingpad.pad import WalkingPad, Controller
from ph4_walkingpad.utils import setup_logging
from bleak.exc import BleakError
import session_history
import asyncio
import yaml
import psycopg2
import time

from datetime import date

app = Flask(__name__)

# minimal_cmd_space does not exist in the version we use from pip, thus we define it here.
# This should be removed once we can take it from the controller
minimal_cmd_space = 0.69

log = setup_logging()
pad.logger = log
ctler = Controller()
bluetooth_loop = None
bluetooth_loop_lock = Lock()
bluetooth_lock = asyncio.Lock()
walk_task = None

# The controller accepts speeds in tenths of a km/h.
SPEED_STEP = 5
MIN_SPEED = 5
MAX_SPEED = 60
BELT_STATES = {0: "idle", 1: "running", 4: "error", 5: "standby"}

last_status = {
    "steps": None,
    "distance": None,
    "time": None
}


def on_new_status(sender, record):

    distance_in_km = record.dist / 100
    print("Received Record:")
    print('Distance: {0}km'.format(distance_in_km))
    print('Time: {0} seconds'.format(record.time))
    print('Steps: {0}'.format(record.steps))

    last_status['steps'] = record.steps
    last_status['distance'] = distance_in_km
    last_status['time'] = record.time


def store_in_db(steps, distance_in_km, duration_in_seconds):
    db_config = load_config()['database']
    if not db_config['host']:
        return

    try:
        conn = psycopg2.connect(host=db_config['host'], port=db_config['port'],
                                dbname=db_config['dbname'], user=db_config['user'], password=db_config['password'])
        cur = conn.cursor()

        date_today = date.today().strftime("%Y-%m-%d")
        duration = int(duration_in_seconds / 60)

        cur.execute("INSERT INTO exercise VALUES ('{0}', {1}, {2}, {3})".format(
            date_today, steps, duration, distance_in_km))
        conn.commit()

    finally:
        cur.close()
        conn.close()


def load_config():
    with open("config.yaml", 'r') as stream:
        try:
            return yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            print(exc)


def save_config(config):
    with open('config.yaml', 'w') as outfile:
        yaml.dump(config, outfile, default_flow_style=False)


async def connect():
    address = load_config()['address']
    print("Connecting to {0}".format(address))
    await ctler.run(address)
    await asyncio.sleep(minimal_cmd_space)


async def disconnect():
    await ctler.disconnect()
    await asyncio.sleep(minimal_cmd_space)


def bluetooth_route(view):
    @wraps(view)
    def run(*args, **kwargs):
        global bluetooth_loop
        # CoreBluetooth callbacks must stay on the loop that opened the connection.
        with bluetooth_loop_lock:
            if bluetooth_loop is None:
                bluetooth_loop = asyncio.new_event_loop()
                Thread(target=bluetooth_loop.run_forever, name="walkingpad-bluetooth", daemon=True).start()
        return asyncio.run_coroutine_threadsafe(view(*args, **kwargs), bluetooth_loop).result()

    return run


@asynccontextmanager
async def pad_connection():
    async with bluetooth_lock:
        try:
            if walk_task is None or not ctler.client or not ctler.client.is_connected:
                await connect()
            yield
        finally:
            if walk_task is None:
                await disconnect()


async def read_belt_status():
    ctler.last_status = None
    await ctler.ask_stats()
    await asyncio.sleep(minimal_cmd_space)
    if ctler.last_status is None:
        raise TimeoutError("The WalkingPad did not report its status")
    return ctler.last_status


@app.get("/")
def control_panel():
    return render_template("control.html")


@app.route("/config/address", methods=['GET'])
def get_config_address():
    config = load_config()
    return str(config['address']), 200


@app.route("/config/address", methods=['POST'])
def set_config_address():
    address = request.args.get('address')
    config = load_config()
    config['address'] = address
    save_config(config)

    return get_config_address()


@app.route("/mode", methods=['GET'])
@bluetooth_route
async def get_pad_mode():
    async with pad_connection():
        mode = (await read_belt_status()).manual_mode

        if (mode == WalkingPad.MODE_STANDBY):
            return "standby"
        elif (mode == WalkingPad.MODE_MANUAL):
            return "manual"
        elif (mode == WalkingPad.MODE_AUTOMAT):
            return "auto"
        else:
            return "Mode {0} not supported".format(mode), 400


@app.route("/mode", methods=['POST'])
@bluetooth_route
async def change_pad_mode():
    new_mode = request.args.get('new_mode')
    print("Got mode {0}".format(new_mode))

    if (new_mode.lower() == "standby"):
        pad_mode = WalkingPad.MODE_STANDBY
    elif (new_mode.lower() == "manual"):
        pad_mode = WalkingPad.MODE_MANUAL
    elif (new_mode.lower() == "auto"):
        pad_mode = WalkingPad.MODE_AUTOMAT
    else:
        return "Mode {0} not supported".format(new_mode), 400

    async with pad_connection():
        await ctler.switch_mode(pad_mode)
        await asyncio.sleep(minimal_cmd_space)

    return new_mode


@app.route("/status", methods=['GET'])
@bluetooth_route
async def get_status():
    async with pad_connection():
        return await get_status_without_connection()


async def get_status_without_connection():
    stats = await read_belt_status()
    state = stats.belt_state
    return {
        "dist": stats.dist / 100,
        "time": stats.time,
        "steps": stats.steps,
        "speed": stats.speed / 10,
        "belt_state": "starting" if state >= 7 else BELT_STATES.get(state, state),
    }


@app.route("/history", methods=['GET'])
@bluetooth_route
async def get_history():
    async with pad_connection():
        await ctler.ask_hist(0)
        await asyncio.sleep(minimal_cmd_space)
        return last_status.copy()

@app.route("/save", methods=['POST'])
def save():
    store_in_db(last_status['steps'], last_status['distance'], last_status['time'])

def send_to_graphite(metric_path, value, timestamp):
    import socket
    message = f"{metric_path} {value} {timestamp}\n"
    try:
        graphite = load_config().get("graphite", {})
        if not graphite.get("host"):
            return
        with socket.create_connection((graphite["host"], graphite.get("port", 2003)), timeout=1) as sock:
            sock.sendall(message.encode('utf-8'))
    except Exception as e:
        print(f"Failed to send data to Graphite: {e}")

async def monitor_walk():
    global walk_task
    last_running_status = None
    started = time.time()
    countdown_deadline = time.monotonic() + 10
    missed_updates = 0
    try:
        async with pad_connection():
            await ctler.ask_hist(0)
            await asyncio.sleep(minimal_cmd_space)

        while True:
            try:
                async with pad_connection():
                    status = await get_status_without_connection()
                missed_updates = 0
            except TimeoutError:
                missed_updates += 1
                if missed_updates >= 3:
                    raise
                await asyncio.sleep(2)
                continue
            state = status["belt_state"]
            if state == "running":
                last_running_status = status
                await asyncio.to_thread(session_history.record, started, status)
            elif state == "error" or (
                state in ("idle", "standby") and (last_running_status or time.monotonic() >= countdown_deadline)
            ):
                break
            await asyncio.sleep(2)
    except Exception:
        log.exception("Could not monitor the WalkingPad")
    finally:
        async with bluetooth_lock:
            walk_task = None
            try:
                await disconnect()
            except Exception:
                log.exception("Could not disconnect from the WalkingPad")

    if last_running_status:
        await asyncio.to_thread(send_walk_metrics, last_running_status)
    return last_running_status


def send_walk_metrics(status):
    timestamp = int(time.time())
    for key in ("time", "dist", "steps"):
        send_to_graphite(f"WalkingPad.{key}", status[key], timestamp)


class ControlConflict(Exception):
    pass


async def start_walk_session(*, reuse_existing=False):
    global walk_task
    async with pad_connection():
        if walk_task is not None:
            if reuse_existing:
                return walk_task
            raise ControlConflict("Todavía hay una sesión activa.")
        stats = await read_belt_status()
        if stats.belt_state not in (0, 5) or stats.speed != 0:
            raise ControlConflict("La cinta debe estar parada para iniciar una sesión.")

        await ctler.switch_mode(WalkingPad.MODE_STANDBY)
        await asyncio.sleep(minimal_cmd_space)
        await ctler.switch_mode(WalkingPad.MODE_MANUAL)
        await asyncio.sleep(minimal_cmd_space)
        await ctler.start_belt()
        # Keep the connection locked until the belt can accept the next command.
        await asyncio.sleep(minimal_cmd_space)
        walk_task = asyncio.create_task(monitor_walk())
        return walk_task


@app.route("/startwalk", methods=['POST'])
@bluetooth_route
async def start_walk():
    try:
        session = await start_walk_session(reuse_existing=True)
    except ControlConflict as error:
        return jsonify(error=str(error)), 409
    return jsonify(await session)


@app.post("/control")
@bluetooth_route
async def send_control():
    payload = request.get_json(silent=True)
    action = payload.get("action") if isinstance(payload, dict) else None
    if action not in ("start", "stop", "faster", "slower"):
        return jsonify(error="Comando no válido."), 400

    try:
        if action == "start":
            await start_walk_session()
        else:
            async with pad_connection():
                if action == "stop":
                    # Standby also cancels the startup countdown.
                    await ctler.switch_mode(WalkingPad.MODE_STANDBY)
                    await asyncio.sleep(minimal_cmd_space)
                else:
                    stats = await read_belt_status()
                    if stats.belt_state != 1 or stats.manual_mode != WalkingPad.MODE_MANUAL:
                        raise ControlConflict("La velocidad se ajusta durante la marcha en modo manual.")
                    step = SPEED_STEP if action == "faster" else -SPEED_STEP
                    speed = min(MAX_SPEED, max(MIN_SPEED, stats.speed + step))
                    if speed != stats.speed:
                        await ctler.change_speed(speed)
                        await asyncio.sleep(minimal_cmd_space)
                    return jsonify(target_speed=speed / 10)
    except ControlConflict as error:
        return jsonify(error=str(error)), 409
    except Exception:
        log.exception("WalkingPad control failed: %s", action)
        return jsonify(error="No se pudo enviar el comando por Bluetooth."), 503
    return jsonify(ok=True)


@app.route("/finishwalk", methods=['POST'])
@bluetooth_route
async def finish_walk():
    async with pad_connection():
        await ctler.switch_mode(WalkingPad.MODE_STANDBY)
        await asyncio.sleep(minimal_cmd_space)
        await ctler.ask_hist(0)
        await asyncio.sleep(minimal_cmd_space)
        history = last_status.copy()
    await asyncio.to_thread(store_in_db, history['steps'], history['distance'], history['time'])
    return history


ctler.handler_last_status = on_new_status

@app.errorhandler(BleakError)
def bluetooth_unavailable(error):
    message = str(error)
    if "authorized" in message.lower():
        message = "Activa WalkingPad en Ajustes del Sistema → Privacidad y seguridad → Bluetooth."
    return jsonify(error=message), 503


@app.get("/sessions")
def sessions():
    from datetime import datetime
    period = request.args.get("period", "7d")
    if period not in session_history.PERIODS:
        return "Periodo desconocido", 400
    rows = session_history.history(period)
    return render_template("sessions.html", rows=rows, periods=session_history.PERIODS, period=period,
                           duration=session_history.duration, local_date=datetime.fromtimestamp)


@app.post("/shutdown")
def shutdown_service():
    if request.remote_addr not in ("127.0.0.1", "::1") or request.headers.get("X-WalkingPad-Panel") != "1":
        return jsonify(error="Esta acción requiere el panel local."), 403
    if walk_task is not None:
        return jsonify(error="Pulsa Stop y espera a que termine la sesión."), 409
    server = app.extensions.get("walkingpad_server")
    if server is None:
        return jsonify(error="Inicia el servicio con restserver.py para poder apagarlo desde el panel."), 409
    response = jsonify(ok=True)
    response.call_on_close(server.shutdown)
    return response


if __name__ == '__main__':
    from argparse import ArgumentParser

    from werkzeug.serving import make_server



    parser = ArgumentParser(description="Run the WalkingPad service")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5678)
    parser.add_argument("--app-child", action="store_true", help="Managed by the macOS window")
    options = parser.parse_args()

    with make_server(options.host, options.port, app, threaded=True) as server:
        app.extensions["walkingpad_server"] = server
        server.log_startup()
        if options.app_child:
            import sys
            import os
            print(server.server_port, flush=True)
            os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
            def window_closed():
                sys.stdin.buffer.read()
                async def finish():
                    task = walk_task
                    if task is not None:
                        async with pad_connection():
                            await ctler.switch_mode(WalkingPad.MODE_STANDBY)
                        await asyncio.wait_for(asyncio.shield(task), timeout=12)
                try:
                    if bluetooth_loop is not None:
                        asyncio.run_coroutine_threadsafe(finish(), bluetooth_loop).result(timeout=20)
                finally:
                    server.shutdown()
            Thread(target=window_closed, daemon=True).start()
        else:
            from macos_panel import start_panel
            start_panel(server.server_port)
        server.serve_forever()
