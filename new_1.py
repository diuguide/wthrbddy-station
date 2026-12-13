"""Phone-based WiFi provisioning; the AP stays available for retries."""

import network
import socket
import time
import utime
import json
from conn import connect_to_wifi, save_wifi_credentials, validate_credentials
from config import (AP_SSID, AP_PASSWORD, SETUP_CLIENT_TIMEOUT,
                    SETUP_REQUEST_TIMEOUT_MS)


# Build on demand to keep the idle station's memory use small.
def get_html_response():
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>wthrbddy | Wi-Fi setup</title>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#eef3ee">
<style>
:root{color-scheme:light;--ink:#173f37;--muted:#64776e;--line:#dae3dc;--green:#24765c}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(ellipse at 90% 0%,#e0ecd9,transparent 55%),#eef3ee;
color:var(--ink);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
min-height:100vh;min-height:100svh;padding:32px 20px;padding-bottom:max(24px,env(safe-area-inset-bottom))}
main{max-width:420px;margin:0 auto}
header{display:flex;align-items:center;gap:10px;margin-bottom:32px}
.mark{display:grid;place-items:center;width:38px;height:38px;border-radius:13px;background:var(--ink);color:#d8eda5}
.brand{font-size:23px;font-weight:750;letter-spacing:-1px}
.tag{margin-left:auto;font-size:10px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;color:var(--muted)}
.steps{display:flex;gap:8px;margin-bottom:27px;font-size:11px;color:var(--muted)}
.steps span{flex:1;border-top:3px solid var(--line);padding-top:9px}
.steps .done{border-color:#93ac9e}.steps .active{border-color:var(--green);color:var(--green);font-weight:700}
h1{font-size:38px;line-height:1.08;letter-spacing:-1.8px;margin:0 0 14px;font-weight:750}
h1 em{font-style:normal;color:var(--green)}
.intro{color:var(--muted);margin:0 0 26px;max-width:300px}
.card{background:#fff;border:1px solid #e0e7df;border-radius:24px;padding:25px 22px;
box-shadow:0 12px 40px #173f3708}
h2{font-size:18px;letter-spacing:-.4px;margin:0 0 22px}
fieldset{border:0;margin:0;padding:0;min-width:0}
label{display:block;font-size:13px;font-weight:650;margin-bottom:8px}
input{display:block;width:100%;min-height:52px;border:1px solid var(--line);border-radius:12px;
background:#fafcf9;color:var(--ink);font:inherit;padding:13px 14px;appearance:none;-webkit-appearance:none}
input::placeholder{color:#87958d;opacity:1}
input:focus{outline:2px solid var(--green);outline-offset:2px;border-color:var(--green)}
input:disabled{opacity:.65}
.field{margin-bottom:20px}.password{position:relative}.password input{padding-right:74px}
button{font:inherit;cursor:pointer;touch-action:manipulation}
.reveal{position:absolute;right:4px;top:4px;min-width:62px;min-height:44px;border:0;
background:transparent;color:var(--green);font-size:12px;font-weight:700;border-radius:8px}
button:focus-visible{outline:2px solid var(--green);outline-offset:3px}
.hint{font-size:12px;color:var(--muted);margin:7px 0 0}
.connect{display:flex;justify-content:center;align-items:center;gap:10px;width:100%;min-height:54px;
border:0;border-radius:13px;background:var(--ink);color:white;font-size:15px;font-weight:650;margin-top:24px}
.connect:active{background:var(--green)}.connect:disabled{cursor:default}
.connect.busy:before{content:"";width:15px;height:15px;border:2px solid #ffffff55;border-top-color:white;
border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.status{font-size:13px;line-height:1.6;padding:14px;border-radius:12px;margin:18px 0 0;overflow-wrap:anywhere}
.status[data-state=busy]{background:#eff4ed;color:var(--ink)}
.status[data-state=error]{background:#fff1e9;color:#913f23}
.status[data-state=success]{background:#e8f4e9;color:#245b3d}
.note{display:flex;gap:10px;margin:20px 4px 0;font-size:12px;line-height:1.7;color:var(--muted)}
.note b{flex-shrink:0;display:grid;place-items:center;width:19px;height:19px;margin-top:2px;
border:1px solid #a1b2a6;border-radius:50%;font-size:11px;font-weight:600}
.note p{margin:0}footer{text-align:center;color:var(--muted);font-size:11px;margin-top:25px}
@media(max-width:350px){body{padding:24px 16px}h1{font-size:34px}.card{padding:22px 18px}.tag{display:none}}
@media(prefers-reduced-motion:reduce){.connect.busy:before{animation:none}}
</style></head><body><main>
<header><span class="mark" aria-hidden="true"><svg width="24" height="24" viewBox="0 0 24 24"
fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>
</svg></span><span class="brand">wthrbddy</span><span class="tag">Station setup</span></header>
<nav class="steps" aria-label="Setup progress"><span class="done">01 &nbsp; Join station</span>
<span id="step2" class="active" aria-current="step">02 &nbsp; Add Wi-Fi</span><span id="step3">03 &nbsp; All set</span></nav>
<h1>Your weather<br>starts <em>here.</em></h1>
<p class="intro">One quick connection, then your station takes it from here.</p>
<section class="card" aria-labelledby="form-title"><h2 id="form-title">Connect to your home Wi-Fi</h2>
<form id="f"><fieldset id="fields">
<div class="field"><label for="s">Wi-Fi name</label>
<input id="s" name="ssid" placeholder="Your home network" maxlength="32" required
autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="next"></div>
<label for="p">Password</label><div class="password">
<input type="password" id="p" name="password" placeholder="Wi-Fi password" maxlength="64"
autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" aria-describedby="password-hint">
<button class="reveal" id="reveal" type="button" aria-controls="p" aria-pressed="false">Show</button></div>
<p class="hint" id="password-hint">Leave blank if your network has no password.</p>
<button class="connect" id="b" type="submit">Connect station <span aria-hidden="true">&#8594;</span></button>
</fieldset></form><p id="m" class="status" role="status" aria-live="polite" hidden></p>
<noscript><p class="hint">Enable JavaScript in Safari to connect your station.</p></noscript></section>
<aside class="note"><b aria-hidden="true">i</b><p>Keep your phone on the setup Wi-Fi until your station
connects, even if it says <strong>No Internet Connection</strong>.</p></aside>
<footer>Next up: live temperature + humidity.</footer>
</main><script>
function el(id){return document.getElementById(id);}
function showStatus(state,text){var m=el('m');m.hidden=false;m.dataset.state=state;m.textContent=text;}
el('reveal').onclick=function(){var show=el('p').type==='password';
el('p').type=show?'text':'password';this.textContent=show?'Hide':'Show';this.setAttribute('aria-pressed',String(show));};
el('f').onsubmit=async function(e){
e.preventDefault();var b=el('b');if(el('fields').disabled)return;
var body=JSON.stringify({ssid:el('s').value,password:el('p').value});
el('fields').disabled=true;b.classList.add('busy');b.textContent='Connecting...';
showStatus('busy','Connecting to your home Wi-Fi. You can follow progress on the station screen.');
var controller=new AbortController();var timer=setTimeout(function(){controller.abort();},35000);
try{var r=await fetch('/wifi',{method:'POST',headers:{'Content-Type':'application/json'},body:body,signal:controller.signal});
var d=await r.json();if(r.ok&&d.status==='success'){
showStatus('success',d.message);b.textContent='Connected';el('step2').className='done';el('step2').removeAttribute('aria-current');
el('step3').className='active';el('step3').setAttribute('aria-current','step');
}else{showStatus('error',d.message||'Could not connect. Check your Wi-Fi name and password, then try again.');el('fields').disabled=false;}
}catch(e){showStatus('error','Connection interrupted. Check the station screen. If setup is still active, reconnect to the setup Wi-Fi and try again.');
el('fields').disabled=false;}finally{clearTimeout(timer);}
b.classList.remove('busy');if(!el('fields').disabled)b.textContent='Try again';};
</script></body></html>"""


def read_request(client):
    """Bound both memory and total read time, including fragmented packets."""
    deadline = utime.ticks_add(utime.ticks_ms(), SETUP_REQUEST_TIMEOUT_MS)

    def receive(size):
        remaining = utime.ticks_diff(deadline, utime.ticks_ms())
        if remaining <= 0:
            raise OSError('Request timed out')
        client.settimeout(min(SETUP_CLIENT_TIMEOUT, remaining / 1000))
        return client.recv(size)

    request = b''
    while b'\r\n\r\n' not in request:
        packet = receive(512)
        if not packet:
            raise ValueError('Incomplete request')
        request += packet
        if len(request) > 4096 and b'\r\n\r\n' not in request:
            raise ValueError('Request too large')
    headers, body = request.split(b'\r\n\r\n', 1)
    if len(headers) > 4096:
        raise ValueError('Headers too large')
    lines = headers.decode().split('\r\n')
    method, path, _ = lines[0].split(' ', 2)
    length = None
    for line in lines[1:]:
        name, _, value = line.partition(':')
        if name.strip().lower() == 'transfer-encoding':
            raise ValueError('Transfer encoding is not supported')
        if name.strip().lower() == 'content-length':
            if length is not None:
                raise ValueError('Duplicate body length')
            length = int(value.strip())
    if method == 'POST' and length is None:
        raise ValueError('Missing body length')
    length = length or 0
    if length < 0 or length > 1024:
        raise ValueError('Invalid body length')
    while len(body) < length:
        packet = receive(length - len(body))
        if not packet:
            raise ValueError('Incomplete body')
        body += packet
    return method, path, body[:length]


def send_response(client, status, body, content_type='application/json'):
    payload = body.encode()
    headers = ('HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\n'
               'Connection: close\r\n\r\n' % (status, content_type, len(payload)))
    client.sendall(headers.encode())
    client.sendall(payload)


def close_socket(sock):
    if sock is not None:
        try:
            sock.close()
        except OSError as error:
            print('Socket close failed:', error)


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
        server.listen(2)
        report('Join on iPhone:', AP_SSID, 'Key:' + AP_PASSWORD,
               'Open Safari:', 'http://', ap_ip + '/')

        while not connected:
            client, address = server.accept()
            print('Setup request from:', address)
            method = None
            saving = False
            try:
                client.settimeout(SETUP_CLIENT_TIMEOUT)
                method, path, body = read_request(client)
                if method == 'GET' and path == '/':
                    send_response(client, '200 OK', get_html_response(), 'text/html')
                    report('In Safari open:', 'http://', ap_ip + '/',
                           'Enter home WiFi', 'SSID + password', 'Tap Connect')
                elif method == 'POST' and path == '/wifi':
                    data = json.loads(body.decode())
                    if not isinstance(data, dict):
                        raise ValueError('Expected WiFi details')
                    ssid, password = validate_credentials(data.get('ssid'), data.get('password', ''))
                    report('Details received', 'Checking WiFi', ssid)
                    last_progress = []

                    def wifi_progress(*lines):
                        last_progress[:] = lines
                        report(*lines)

                    if connect_to_wifi(ssid, password, progress=wifi_progress):
                        report('WiFi connected', 'Saving settings')
                        saving = True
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
                               'Safari: http://', ap_ip + '/')
                        send_response(client, '400 Bad Request', json.dumps({
                            'status': 'error',
                            'message': reason + '. Check your home WiFi credentials and retry.'}))
                else:
                    send_response(client, '404 Not Found', json.dumps({
                        'status': 'error', 'message': 'Open / for WiFi setup.'}))
            except Exception as error:
                print('Setup request failed:', error)
                if not connected:
                    if method == 'POST':
                        report('Save failed' if saving else 'Check WiFi name', 'Retry on phone',
                               'Safari: http://', ap_ip + '/')
                    try:
                        send_response(client, '400 Bad Request', json.dumps({
                            'status': 'error', 'message': 'Could not save settings. Please retry.' if saving
                            else 'Enter your home Wi-Fi name and password, then try again.'}))
                    except OSError:
                        pass
            finally:
                close_socket(client)
        # Give the phone time to receive the success response before AP shutdown.
        time.sleep(0.25)
        return True
    except Exception as error:
        print('Access point setup failed:', error)
        report('Setup unavailable', 'Click 5x to retry')
        return False
    finally:
        close_socket(server)
        try:
            ap.active(False)
        except OSError as error:
            print('AP shutdown failed:', error)


if __name__ == '__main__':
    if run_setup():
        from main import main
        main()
