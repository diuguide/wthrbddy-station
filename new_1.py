"""Phone-based WiFi provisioning; the AP stays available for retries."""

import network
import socket
import time
import json
from conn import connect_to_wifi, save_wifi_credentials
from config import AP_SSID, AP_PASSWORD


# Build on demand to keep the idle station's memory use small.
def get_html_response():
    return ("<!doctype html><html><head><title>WiFi Setup</title>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "</head><body><h2>wthrbddy WiFi Setup</h2>"
            "<p>Enter your home WiFi credentials. Keep your phone connected to "
            "the setup network, even if it says there is no internet.</p>"
            "<form id='f'>SSID: <input id='s' maxlength='32' required><br>"
            "Password: <input type='password' id='p' maxlength='64'><br>"
            "<button id='b' type='submit'>Connect</button></form>"
            "<p id='m' role='status'></p><script>"
            "document.getElementById('f').onsubmit=async function(e){"
            "e.preventDefault();var b=document.getElementById('b');"
            "var m=document.getElementById('m');b.disabled=true;"
            "m.textContent='Connecting to home WiFi... Check the station screen.';"
            "try{var r=await fetch('/wifi',{method:'POST',"
            "headers:{'Content-Type':'application/json'},"
            "body:JSON.stringify({ssid:document.getElementById('s').value,"
            "password:document.getElementById('p').value})});"
            "var d=await r.json();m.textContent=d.message;"
            "if(!r.ok)b.disabled=false;"
            "}catch(e){m.textContent='Connection interrupted. Check the station "
            "screen; if setup is still active, reconnect and try again.';"
            "b.disabled=false;}};</script></body></html>")


def read_request(client):
    """Read bounded headers/body, including body bytes in the first packet."""
    request = b''
    while b'\r\n\r\n' not in request:
        packet = client.recv(512)
        if not packet:
            raise ValueError('Incomplete request')
        request += packet
        if len(request) > 4096:
            raise ValueError('Request too large')
    headers, body = request.split(b'\r\n\r\n', 1)
    lines = headers.decode().split('\r\n')
    method, path, _ = lines[0].split(' ', 2)
    length = 0
    for line in lines[1:]:
        name, _, value = line.partition(':')
        if name.lower() == 'content-length':
            length = int(value.strip())
    if length < 0 or length > 1024:
        raise ValueError('Invalid body length')
    while len(body) < length:
        packet = client.recv(length - len(body))
        if not packet:
            raise ValueError('Incomplete body')
        body += packet
    return method, path, body[:length]


def send_response(client, status, body, content_type='application/json'):
    payload = body.encode()
    headers = ('HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n'
               'Connection: close\r\n\r\n' % (status, content_type, len(payload)))
    client.sendall(headers.encode())
    client.sendall(payload)


def run_setup(progress=None):
    if progress is None:
        try:
            import weather_display
            weather_display.initialize()
            progress = weather_display.message
        except Exception as error:
            print('OLED unavailable:', error)

    def report(*lines):
        print(*lines)
        if progress is not None:
            progress(*lines)

    ap = network.WLAN(network.AP_IF)
    server = None
    connected = False
    try:
        report('Starting setup', 'Creating WiFi AP')
        ap.config(essid=AP_SSID, password=AP_PASSWORD)
        ap.active(True)
        for _ in range(10):
            if ap.active():
                break
            time.sleep(1)
        if not ap.active():
            raise OSError('Access point did not start')
        ap_ip = ap.ifconfig()[0]
        report('Starting setup', 'Opening web page', ap_ip)
        server = socket.socket()
        server.bind(socket.getaddrinfo('0.0.0.0', 80)[0][-1])
        server.listen(1)
        report('On phone join:', AP_SSID, 'Key:' + AP_PASSWORD,
               'Open http://', ap_ip, 'Enter home WiFi')

        while not connected:
            client, address = server.accept()
            print('Setup request from:', address)
            try:
                client.settimeout(10)
                method, path, body = read_request(client)
                if method == 'GET' and path == '/':
                    send_response(client, '200 OK', get_html_response(), 'text/html')
                    report('Setup page open', 'Enter home WiFi', 'SSID + password',
                           'then tap Connect', 'Keep phone on', 'setup network')
                elif method == 'POST' and path == '/wifi':
                    data = json.loads(body.decode())
                    ssid = data.get('ssid')
                    password = data.get('password', '')
                    if (not isinstance(ssid, str) or not ssid or
                            len(ssid.encode()) > 32 or not isinstance(password, str) or
                            len(password.encode()) > 64):
                        raise ValueError('Invalid SSID or password')
                    report('Details received', 'Checking WiFi', ssid)
                    last_progress = []

                    def wifi_progress(*lines):
                        last_progress[:] = lines
                        report(*lines)

                    if connect_to_wifi(ssid, password, progress=wifi_progress):
                        report('WiFi connected', 'Saving settings')
                        save_wifi_credentials(ssid, password)
                        # Provisioning has succeeded even if the phone leaves
                        # before it can receive the response.
                        connected = True
                        report('Settings saved', 'WiFi connected', 'Starting weather')
                        send_response(client, '200 OK', json.dumps({
                            'status': 'success',
                            'message': 'WiFi connected and saved! The station is starting '
                                       'weather readings. You can leave the setup network.'}))
                    else:
                        reason = last_progress[0] if last_progress else 'WiFi failed'
                        report(reason, 'Retry on phone', 'Check SSID/key',
                               'Open http://', ap_ip)
                        send_response(client, '400 Bad Request', json.dumps({
                            'status': 'error',
                            'message': reason + '. Check your home WiFi credentials and retry.'}))
                else:
                    send_response(client, '404 Not Found', json.dumps({
                        'status': 'error', 'message': 'Open / for WiFi setup.'}))
            except Exception as error:
                print('Setup request failed:', error)
                if not connected:
                    report('Setup error', 'Retry on phone', 'Open http://', ap_ip)
                    try:
                        send_response(client, '400 Bad Request', json.dumps({
                            'status': 'error', 'message': 'Setup could not finish. Please retry.'}))
                    except OSError:
                        pass
            finally:
                client.close()
        return True
    except Exception as error:
        print('Access point setup failed:', error)
        report('Setup unavailable', 'Click 5x to retry')
        return False
    finally:
        if server is not None:
            server.close()
        ap.active(False)


if __name__ == '__main__':
    if run_setup():
        import temp_1
