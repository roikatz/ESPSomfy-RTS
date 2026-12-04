#!/usr/bin/env python3
"""Mock ESPSomfy RTS device, for trying the web UI without any hardware.

Serves the real files in ../data, answers the subset of the REST API needed to
add, edit, pair and operate shades, and runs the event socket on port 8080 (the
UI hard codes that port). Nothing is transmitted: every frame the firmware
would send is printed, listed at /mock/log and shown under Radio > Logs.

    python tools/mock_device.py              then open http://localhost:8000

This re-implements the firmware's command routing in Python. It exercises the
UI and the HTTP contract, not the C++ code or the radio. State is in memory.
Standard library only.
"""
import argparse
import base64
import hashlib
import json
import os
import socket
import socketserver
import struct
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
WS_PORT = 8080
DIMLIGHT = 17
TOGGLE_TYPES = (5, 14, 15, 16)
COMMANDS = {c.lower(): c for c in (
    'My', 'Up', 'Down', 'MyUp', 'MyDown', 'UpDown', 'MyUpDown', 'Prog', 'SunFlag',
    'Flag', 'StepUp', 'StepDown', 'Toggle', 'Sensor', 'Stop', 'Favorite')}

lock = threading.RLock()
clients = set()
tx_log = []


def make_shade(shade_id, name, shade_type, **extra):
    shade = dict(
        shadeId=shade_id, roomId=0, name=name, remoteAddress=100000 + shade_id,
        upTime=10000, downTime=10000, tiltTime=7000, stepSize=100, paired=False,
        lastRollingCode=0, position=0, target=0, direction=0, tiltType=0,
        tiltPosition=0, tiltTarget=0, tiltDirection=0, myPos=-1, myTiltPos=-1,
        shadeType=shade_type, bitLength=56, proto=0, flags=0, flipCommands=False,
        flipPosition=False, inGroup=False, sunSensor=False, light=False, repeats=1,
        sortOrder=shade_id, gpioUp=0, gpioDown=0, gpioMy=0, gpioLLTrigger=False,
        simMy=False, linkedRemotes=[])
    shade.update(extra)
    return shade


shades = {1: make_shade(1, 'Hall Light', DIMLIGHT),
          2: make_shade(2, 'Patio Shade', 0, paired=True, myPos=40)}
last_sent = {}  # shadeId -> command last transmitted
hold_log = []  # start, refresh and stop of held buttons

general = dict(fwVersion='v2.4.7 (mock)', chipModel='', serverId='MOCK', hostname='espsomfy-mock',
               ssdpBroadcast=False, checkForUpdate=False, ntpServer='pool.ntp.org', posixZone='UTC0')
network = dict(connType=0,
               ethernet=dict(boardType=0, phyType=0, phyAddress=0, CLKMode=0, PWRPin=0, MDCPin=23,
                             MDIOPin=18, hardwired=False, wirelessFallback=False),
               wifi=dict(ssid='mock-network', passphrase='', hidden=False, roaming=False),
               ip=dict(dhcp=True, ip='127.0.0.1', subnet='', gateway='', dns1='', dns2=''))
mqtt = dict(enabled=False, pubDisco=False, protocol='mqtt://', hostname='', port=1883,
            username='', password='', rootTopic='', discoTopic='homeassistant')
transceiver = dict(config=dict(type=56, proto=0, enabled=True, radioInit=True, SCKPin=18, TXPin=13,
                               RXPin=12, MOSIPin=23, MISOPin=19, CSNPin=5, frequency=433.42,
                               rxBandwidth=99.97, deviation=47.6, txPower=10))


def emit(event, payload):
    data = ('42[%s,%s]' % (event, json.dumps(payload))).encode()
    if len(data) < 126:
        header = bytes([0x81, len(data)])
    else:
        header = bytes([0x81, 126]) + struct.pack('>H', len(data))
    with lock:
        for conn in list(clients):
            try:
                conn.sendall(header + data)
            except OSError:
                clients.discard(conn)


def transmit(shade, command, repeat, held=False, raw=False):
    """Record a frame. A held repeat keeps the rolling code of the original press."""
    if shade['flipCommands']:
        command = {'Up': 'Down', 'Down': 'Up', 'MyUp': 'MyDown', 'MyDown': 'MyUp',
                   'StepUp': 'StepDown', 'StepDown': 'StepUp'}.get(command, command)
    if not held:
        shade['lastRollingCode'] += 1
    last_sent[shade['shadeId']] = command
    entry = dict(time=time.strftime('%H:%M:%S'), shadeId=shade['shadeId'], name=shade['name'],
                 address=shade['remoteAddress'], command=command, rollingCode=shade['lastRollingCode'],
                 repeat=repeat, held=held, raw=raw)
    tx_log.append(entry)
    del tx_log[:-500]
    print('TX shade=%(shadeId)s (%(name)s) cmd=%(command)s rcode=%(rollingCode)s '
          'repeat=%(repeat)s held=%(held)s raw=%(raw)s' % entry, flush=True)
    emit('remoteFrame', dict(encKey=0xA0 | (shade['lastRollingCode'] & 0x0F), address=shade['remoteAddress'],
                             rcode=shade['lastRollingCode'], command=command, rssi=0,
                             bits=shade['bitLength'], proto=shade['proto'], valid=True, sync=2, pulses=[]))


def hold_event(shade, what, ms=''):
    """The firmware repeats a held frame without a break while the page keeps refreshing it."""
    hold_log.append(dict(time=time.time(), shadeId=shade['shadeId'], event=what))
    del hold_log[:-500]
    print('HOLD shade=%s %s %s' % (shade['shadeId'], what, ms), flush=True)


def move_to(shade, position):
    # Shades arrive instantly; travel time is not simulated.
    shade['position'] = shade['target'] = position
    emit('shadeState', shade)


def send_command(shade, command, repeat):
    """Mirrors SomfyShade::sendCommand."""
    if shade['shadeType'] == DIMLIGHT:
        transmit(shade, command, repeat)
    elif command in ('Up', 'Down'):
        transmit(shade, command, repeat)
        move_to(shade, 0 if command == 'Up' else 100)
    elif command == 'My' and shade['shadeType'] not in TOGGLE_TYPES + (9,):
        # An idle shade treats My as "go to the favorite" and may send nothing.
        if shade['shadeType'] != 10 and shade['myPos'] >= 0 and shade['myPos'] != shade['position']:
            transmit(shade, command, repeat)
            move_to(shade, shade['myPos'])
        else:
            print('-- shade=%s My ignored (no favorite to move to)' % shade['shadeId'], flush=True)
    else:
        transmit(shade, command, repeat)


class Api(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DATA_DIR, **kwargs)

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def reply(self, body, status=200):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def fail(self, desc, status=500):
        self.reply(dict(status='ERROR', desc=desc), status)

    def do_GET(self):
        if not self.api():
            super().do_GET()

    def do_PUT(self):
        if not self.api():
            self.fail('Not supported by the mock device.', 404)

    do_POST = do_PUT

    def api(self):
        url = urlsplit(self.path)
        args = {k: v[0] for k, v in parse_qs(url.query).items()}
        length = int(self.headers.get('Content-Length') or 0)
        if length:
            try:
                body = json.loads(self.rfile.read(length))
                if isinstance(body, dict):
                    args.update(body)
            except ValueError:
                pass
        handler = getattr(self, 'api_' + url.path.strip('/').replace('/', '_'), None)
        if handler is None:
            return False
        with lock:
            handler(args)
        return True

    def shade(self, args):
        shade = shades.get(int(args.get('shadeId', 255)))
        if shade is None:
            self.fail('Shade with the specified id not found.')
        return shade

    def api_mock_log(self, args):
        self.reply(tx_log)

    def api_loginContext(self, args):
        self.reply(dict(type=0, permissions=0, serverId='MOCK', version=general['fwVersion'],
                        model='ESPSomfyRTS', hostname=general['hostname']))

    def api_modulesettings(self, args):
        self.reply(general)

    def api_networksettings(self, args):
        self.reply(network)

    def api_mqttsettings(self, args):
        self.reply(mqtt)

    def api_getSecurity(self, args):
        self.reply(dict(type=0, username='', password='', pin='', permissions=0))

    def api_controller(self, args):
        self.reply(dict(maxRooms=16, maxShades=32, maxGroups=16, maxGroupedShades=32, maxLinkedRemotes=7,
                        startingAddress=100000, transceiver=transceiver, rooms=[],
                        shades=list(shades.values()), groups=[], repeaters=[]))

    def api_getReleases(self, args):
        version = dict(name='v2.4.8', major=2, minor=4, build=8, suffix='')
        self.reply(dict(fwVersion=version, appVersion=version, releases=[dict(
            id='1', name='v2.4.8 (mock)', draft=False, preRelease=False, main=False, hasFS=True,
            hwVersions='32,s3', version=version)]))

    def api_saveRadio(self, args):
        transceiver['config'].update(args.get('config', {}))
        self.reply(transceiver)

    def api_shades(self, args):
        self.reply(list(shades.values()))

    def api_rooms(self, args):
        self.reply([])

    api_groups = api_repeaters = api_rooms

    def api_shade(self, args):
        shade = self.shade(args)
        if shade:
            self.reply(shade)

    def api_getNextShade(self, args):
        shade_id = next(i for i in range(1, 33) if i not in shades)
        self.reply(make_shade(shade_id, '', 0))

    def api_addShade(self, args):
        shade_id = next(i for i in range(1, 33) if i not in shades)
        shades[shade_id] = make_shade(shade_id, '', 0)
        self.api_saveShade(dict(args, shadeId=shade_id))

    def api_saveShade(self, args):
        shade = self.shade(args)
        if shade:
            shade.update({k: v for k, v in args.items() if k in shade and k != 'shadeId'})
            if shade['shadeType'] == DIMLIGHT:
                shade.update(tiltType=0, direction=0, position=50, target=50)
            self.reply(shade)

    def api_deleteShade(self, args):
        shades.pop(int(args.get('shadeId', 255)), None)
        self.reply(dict(status='OK'))

    def api_shadeSortOrder(self, args):
        self.reply(dict(status='OK'))

    def parse_command(self, args):
        return COMMANDS.get(str(args.get('command', 'My')).lower(), 'My')

    def api_shadeCommand(self, args):
        shade = self.shade(args)
        if not shade:
            return
        repeat = int(args.get('repeat', 0)) or shade['repeats']
        if 'target' in args:
            if shade['shadeType'] != DIMLIGHT:
                target = int(args['target'])
                if target != shade['position']:
                    transmit(shade, 'Up' if target < shade['position'] else 'Down', repeat)
                    move_to(shade, target)
        elif str(args.get('raw', '')).lower() in ('true', '1'):
            transmit(shade, self.parse_command(args), repeat, raw=True)
        else:
            send_command(shade, self.parse_command(args), repeat)
        if int(args.get('hold', 0) or 0) > 0 and 'target' not in args:
            hold_event(shade, 'start', args['hold'])
        self.reply(shade)

    def api_repeatCommand(self, args):
        shade = self.shade(args)
        if not shade:
            return
        command = self.parse_command(args)
        raw = str(args.get('raw', '')).lower() in ('true', '1')
        repeat = int(args.get('repeat', shade['repeats']))
        sent = command
        if shade['flipCommands']:
            sent = {'Up': 'Down', 'Down': 'Up'}.get(command, command)
        hold = int(args.get('hold', -1))
        if hold == 0:
            hold_event(shade, 'stop')
            return self.reply([shade])
        if hold > 0 and last_sent.get(shade['shadeId']) == sent:
            # The real firmware keeps the frame going itself; a refresh only extends it.
            hold_event(shade, 'refresh', hold)
            return self.reply([shade])
        time.sleep(0.1)  # roughly the airtime of a frame burst
        if last_sent.get(shade['shadeId']) == sent:
            transmit(shade, command, repeat, held=True, raw=raw)
        elif raw:
            transmit(shade, command, repeat, raw=True)
        else:
            send_command(shade, command, repeat)
        self.reply([shade])

    def api_tiltCommand(self, args):
        shade = self.shade(args)
        if shade:
            if shade['shadeType'] != DIMLIGHT and 'command' in args:
                transmit(shade, self.parse_command(args), shade['repeats'])
            self.reply(shade)

    def paired(self, args, value):
        shade = self.shade(args)
        if shade:
            shade['paired'] = value
            self.reply(shade)

    def api_setPaired(self, args):
        self.paired(args, bool(args.get('paired')))

    def api_pairShade(self, args):
        shade = self.shade(args)
        if shade:
            transmit(shade, 'Prog', 7)
            self.paired(args, True)

    def api_unpairShade(self, args):
        shade = self.shade(args)
        if shade:
            transmit(shade, 'Prog', 7)
            self.paired(args, False)


class EventSocket(socketserver.BaseRequestHandler):
    """Just enough of a WebSocket server to push events to the UI."""

    def handle(self):
        request = b''
        while b'\r\n\r\n' not in request:
            chunk = self.request.recv(1024)
            if not chunk:
                return
            request += chunk
        headers = dict(line.split(': ', 1) for line in request.decode('latin1').split('\r\n') if ': ' in line)
        key = {k.lower(): v for k, v in headers.items()}.get('sec-websocket-key')
        if not key:
            return
        accept = base64.b64encode(hashlib.sha1(
            (key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
        self.request.sendall(('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n'
                              'Connection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n' % accept).encode())
        with lock:
            clients.add(self.request)
        try:
            while True:
                data = self.request.recv(1024)
                if not data or data[0] & 0x0F == 0x8:  # closed
                    break
        except OSError:
            pass
        finally:
            with lock:
                clients.discard(self.request)


class SocketServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    # On Windows SO_REUSEADDR would let a second copy silently share the port.
    allow_reuse_address = os.name != 'nt'


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--port', type=int, default=8000, help='web UI port (default 8000)')
    parser.add_argument('--host', default='127.0.0.1', help='use 0.0.0.0 to test from a phone')
    options = parser.parse_args()
    events = SocketServer((options.host, WS_PORT), EventSocket)
    threading.Thread(target=events.serve_forever, daemon=True).start()
    web = ThreadingHTTPServer((options.host, options.port), Api)
    print('Mock device at http://localhost:%d (events on %d). Ctrl+C to stop.' % (options.port, WS_PORT), flush=True)
    try:
        web.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
