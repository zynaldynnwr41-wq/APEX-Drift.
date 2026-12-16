"""Gameplay, input, Web Audio, WebGL and fallback browser smoke tests."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import launch, serve


def check_game(pw, url, tablet, full):
    browser = pw.webkit.launch() if tablet else launch(pw)
    page = browser.new_page(viewport={'width': 1024 if tablet else 1280, 'height': 768 if tablet else 720},
                            has_touch=tablet, is_mobile=tablet, device_scale_factor=2 if tablet else 1)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if 'NS9 3D renderer' in m.text or 'INVALID_OPERATION' in m.text else None)
    pending_sdk = []
    page.route('**/crazygames-sdk-v3.js', lambda r: pending_sdk.append(r))
    # Step the game's actual loop deterministically, leaving browser UI animation enabled.
    page.add_init_script("""
        const raf=window.requestAnimationFrame.bind(window);
        window.requestAnimationFrame=fn=>fn.name==='loop'?(window.raceLoop=fn,1):raf(fn);
        localStorage.setItem('apex.tutorialSeen','1');
    """)
    page.goto(url, wait_until='domcontentloaded', timeout=10000)
    # A stalled third-party download must not delay the menu.
    assert pending_sdk and page.locator('#start').is_visible()
    pending_sdk.pop().abort()
    assert page.evaluate("state==='menu' && !!window.THREE && carStyles.length===19 && circuits.length===9")
    assert page.evaluate("$('graphics').value") == ('low' if tablet else 'high')
    print(page.evaluate(Path(__file__).with_name('driving.js').read_text()))
    print(page.evaluate(Path(__file__).with_name('audio.js').read_text()))
    page.locator('#de').click()
    page.locator('[data-mode="3"]').click()
    if tablet:
        page.locator('#start').tap()
    else:
        page.locator('#start').click()
    assert page.evaluate("state==='play' && !lights && !!motorAudio?.effects")
    if tablet:
        page.evaluate("""() => {
         const wheel=$('touchWheel'),gas=document.querySelector('[data-k="ArrowUp"]');
         const emit=(el,type,id,x,y)=>el.dispatchEvent(new PointerEvent(type,{bubbles:true,pointerId:id,clientX:x,clientY:y}));
         const r=wheel.getBoundingClientRect();
         emit(gas,'pointerdown',2);emit(wheel,'pointerdown',1,r.x+r.width/2,r.y+4);
         emit(wheel,'pointermove',1,r.right-4,r.y+r.height/2);
        }""")
        assert page.evaluate("wheelSteer>.7 && down('ArrowUp')")
        page.evaluate("pause();pause()")
        assert page.evaluate("!wheelSteer&&!keys.size&&!document.querySelector('.held')")
        assert page.locator('#touch').is_visible()
    page.keyboard.down('w')
    page.evaluate("raceLoop(last+50)")
    assert page.evaluate("!failed3&&!!engine3&&drive.throttle>0&&engine3.r.info.render.calls>0")
    assert page.evaluate('engine3.r.domElement.width*engine3.r.domElement.height') <= (1050000 if tablet else 3200000)
    page.keyboard.press('c')
    page.evaluate("raceLoop(last+50)")
    assert page.evaluate("$('perspective').value==='cockpit' && engine3.camera.fov===63 && !failed3")
    page.keyboard.press('c')
    page.keyboard.up('w')
    page.evaluate("raceLoop(last+50)")
    assert page.evaluate("engine3.camera.fov===57 && engine3.car.visible")
    page.evaluate("$('volume').click()")
    page.wait_for_timeout(160)
    assert page.evaluate("motorAudio.ac.state==='running'&&master.gain.value<.01")
    # Change circuit and weather without reloading. The item mesh must follow each rebuild.
    for i in range(19 if full else 3):
        data = page.evaluate("""i=>{
         selectedCar=i;setCircuit((i+1)%9);$('weather').value=['rain','dusk','cloud','sun'][i%4];
         nextRace();render();
         return [failed3,engine3.bolts.parent===engine3.scene,engine3.r.info.memory.textures];
        }""", i)
        assert not data[0] and data[1] and data[2] < 60, (i, data)
    if tablet:
        page.set_viewport_size({'width': 768, 'height': 1024})
        page.wait_for_function('W===768&&H===1024')
        page.evaluate('render()')
        assert page.evaluate('engine3.camera.aspect===.75')
    if full:
        page.evaluate("""() => {
          window.loss=engine3.r.getContext().getExtension('WEBGL_lose_context');
          loss.loseContext();
        }""")
        page.wait_for_function('engine3.lost===true')
        page.evaluate('render()')
        page.wait_for_timeout(350)
        page.evaluate('loss.restoreContext()')
        page.wait_for_function('engine3.lost===false')
        assert page.evaluate('render();!failed3 && engine3.bolts.parent===engine3.scene')
    page.evaluate("window.THREE=undefined;render();$('cameraBtn').click();render()")
    assert page.evaluate("!!grass.length && !!terrainMaps[selectedTrack%3]")
    assert not errors, errors
    print('Browser checks passed', browser.browser_type.name)
    browser.close()


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--tablet', action='store_true')
    args.add_argument('--full', action='store_true')
    opts = args.parse_args()
    with serve() as url, sync_playwright() as pw:
        check_game(pw, url, opts.tablet, opts.full)
