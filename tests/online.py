"""Two real Chromium pages, bundled PeerJS and WebRTC. Only signalling is local."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import launch, serve

ROOT = Path(__file__).resolve().parents[1]


def local_signalling(context):
    # Keep data traffic on the local network without depending on public STUN/TURN.
    peer = (ROOT / 'peer.js').read_text() + """
    window.Peer = class extends window.Peer {
      constructor(id){super(id || crypto.randomUUID(), {config:{iceServers:[]}})}
    };
    """
    context.route('**/peer.js', lambda r: r.fulfill(body=peer, content_type='application/javascript'))
    channels = {}

    def signal(ws):
        from urllib.parse import parse_qs, urlparse
        sender = parse_qs(urlparse(ws.url).query)['id'][0]
        channels[sender] = ws

        def forward(raw):
            msg = json.loads(raw)
            if msg['type'] == 'HEARTBEAT':
                return
            dst = channels.get(msg['dst'])
            if dst:
                dst.send(json.dumps(dict(msg, src=sender)))
            else:
                ws.send(json.dumps({'type': 'EXPIRE', 'src': msg['dst']}))

        ws.on_message(forward)
        ws.send('{"type":"OPEN"}')

    context.route_web_socket('wss://0.peerjs.com/**', signal)


def test_online(pw, url):
    browser = launch(pw)
    context = browser.new_context()
    context.route('**/crazygames-sdk-v3.js', lambda r: r.abort())
    local_signalling(context)
    errors = []
    host, guest = context.new_page(), context.new_page()
    for page in [host, guest]:
        page.set_default_timeout(7000)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda m: print(m.text[:240]) if m.type == 'warning' else None)
        page.goto(url)
        # Separate the network test from GPU and audio load.
        page.evaluate('render=()=>{}; window.AudioContext=undefined')
    host.evaluate("mode=1;setCircuit(3);$('weather').value='rain'")
    for page in [host, guest]:
        page.locator('#online').click()
    host.locator('#createRoom').click()
    host.wait_for_function('room?.ids?.length===1')
    code = host.evaluate('room.code')
    assert len(code) == 6 and code.isdigit()
    wrong = str((int(code) + 1) % 1000000).zfill(6)
    guest.locator('#digits input').first.press_sequentially(wrong)
    guest.locator('#joinRoom').click()
    guest.wait_for_function("room===null && lobby.open && !$('roomForm').hidden")
    guest.locator('#digits input').first.press_sequentially(code)
    guest.locator('#joinRoom').click()
    guest.wait_for_function('room?.ids?.length===2 && Number.isFinite(room.bestTrip)')
    host.locator('#goRoom').click()
    guest.wait_for_function('room?.running && rivals.length===1')
    host.wait_for_function('rivals.length===1')
    assert guest.evaluate("selectedTrack===3 && $('weather').value==='rain'")
    starts = [p.evaluate('performance.timeOrigin+room.greenAt') for p in (host, guest)]
    assert abs(starts[0]-starts[1]) < 100, starts
    guest.keyboard.down('w')
    guest.wait_for_function('speedKmh()>20')
    host.wait_for_function('Math.hypot(rivals[0].vx,rivals[0].vz)>4')
    assert host.evaluate("Array.from(room.links.values())[0].peerConnection.connectionState==='connected'")
    guest.evaluate("keys.clear();car.x=cells[0].x;car.z=cells[0].z;car.vx=car.vz=0")
    guest.wait_for_function('boostSerial===1&&charge===2')
    assert host.evaluate('cells[0].until>elapsed')
    paused_at = guest.evaluate('pause();elapsed')
    guest.wait_for_function('t=>state==="pause" && elapsed>t+.25', arg=paused_at)
    guest.evaluate('pause();finish()')
    host.wait_for_function('rivals[0].done>0')
    host.evaluate('finish()')
    guest.wait_for_function("$('help').textContent.includes('2.')")
    host.locator('#home').click()
    guest.wait_for_function('room===null&&lobby.open')
    assert guest.evaluate("state==='menu'&&!$('start').disabled&&selectedTrack===0")
    assert not errors, errors
    print('WebRTC, retry, clock, motion, shared boost, pause, results and disconnect passed', starts)
    browser.close()


if __name__ == '__main__':
    with serve() as url, sync_playwright() as pw:
        test_online(pw, url)
