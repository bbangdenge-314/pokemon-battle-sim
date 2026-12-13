"""v8 라이브 배포 확인 — 실제 GitHub Pages URL에서 배지 · 컷인 · 콘솔 에러

  python3 tools/live_check_v8.py
"""
import json, os, time
from playwright.sync_api import sync_playwright

URL = 'https://bbangdenge-314.github.io/pokemon-battle-sim/?v=20261213c'
OUT_DIR = '/workspace/downloads/pokemon-battle-sim'
os.makedirs(OUT_DIR, exist_ok=True)

STUB = r"""
(() => {
  const spoken = [];
  class FakeUtterance { constructor(t) { this.text = t; this.lang = ''; } }
  const synth = {
    speaking: false, pending: false,
    speak(u) { spoken.push(u.text); if (u.onstart) u.onstart(); },
    cancel() {}, getVoices() { return [{ name: 'Test Korean', lang: 'ko-KR', localService: true, default: true }]; },
    addEventListener() {}, removeEventListener() {}, onvoiceschanged: null
  };
  try { Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true }); } catch (e) { window.speechSynthesis = synth; }
  try { Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: FakeUtterance, configurable: true }); } catch (e) { window.SpeechSynthesisUtterance = FakeUtterance; }
  window.__spoken = spoken;
})();
"""

checks = []


def check(name, ok, got=''):
    checks.append({'step': name, 'ok': bool(ok), 'got': str(got)})
    print(('[OK]  ' if ok else '[FAIL]') + f' {name} :: {got}')


resp = None
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1440, 'height': 900})
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(STUB)
    pg.set_default_timeout(30000)
    r = pg.goto(URL, wait_until='load')
    print('HTTP', r.status if r else None)
    check('라이브 URL HTTP 200', r is not None and r.status == 200, r.status if r else None)
    pg.wait_for_timeout(1500)

    pg.locator('#startBtn').click()
    pg.wait_for_timeout(500)
    badge = pg.locator('.ver-badge').inner_text().strip()
    hero = pg.evaluate("() => document.querySelector('.hero-scroll').textContent.trim()")
    check('라이브 v8 배지', badge == 'v8', badge)
    check('라이브 인트로 v8 표기', hero.endswith('v8'), hero)

    pg.evaluate("() => window.PBS.setTeams([6, 150, 25], [9, 94, 445])")
    pg.evaluate("() => window.PBS.go(4)")
    pg.wait_for_timeout(900)
    pg.locator('#startBattle').click()
    pg.wait_for_selector('#screenBattle.active', timeout=30000)
    pg.wait_for_timeout(800)
    pg.locator('#speedGroup button[data-speed="2"]').click()

    cut = None
    t0 = time.time()
    while time.time() - t0 < 30:
        st = pg.evaluate("() => ({ active: window.PBS.battle().info().cutin.active })")
        if st['active']:
            cut = st
            break
        pg.wait_for_timeout(90)
    check('라이브 컷인 등장', bool(cut), 'cutin')
    if cut:
        pg.wait_for_timeout(300)
        dom = pg.evaluate("""() => ({
          mon: document.querySelector('#ciMon').textContent.trim(),
          move: document.querySelector('#ciMove').textContent.trim(),
          imgW: document.querySelector('#ciImg').naturalWidth
        })""")
        check('라이브 컷인 이름/기술명', len(dom['mon']) > 1 and len(dom['move']) > 1, json.dumps(dom, ensure_ascii=False))
        check('라이브 컷인 일러스트 로드', dom['imgW'] > 100, dom['imgW'])
        spoken = pg.evaluate("() => window.__spoken.map(s => s)")
        check('라이브 컷인 음성 호출', any(s.endswith('!') for s in spoken), spoken[-2:])
        pg.screenshot(path=f'{OUT_DIR}/v8_live_cutin.png')
        t1 = pg.evaluate("() => window.PBS.battle().battle.time")
        pg.wait_for_timeout(400)
        t2 = pg.evaluate("() => window.PBS.battle().battle.time")
        check('라이브 컷인 중 전투 정지', abs(t1 - t2) < 0.005, f'{t1} → {t2}')

    pg.wait_for_timeout(2500)
    pg.screenshot(path=f'{OUT_DIR}/v8_live_arena.png')
    info = pg.evaluate("() => window.PBS.battle().info()")
    check('라이브 특수 기술 발동 누적', info['specialCount'] >= 1, info['specialCount'])
    check('라이브 콘솔 에러 0건', len(errs) == 0, errs[:5])
    b.close()

failed = [c for c in checks if not c['ok']]
result = {'url': URL, 'checks': checks, 'pass': f'{len(checks) - len(failed)}/{len(checks)}', 'failed': failed}
with open(f'{OUT_DIR}/v8_live_check.json', 'w') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print(json.dumps({'pass': result['pass'], 'failed': failed}, ensure_ascii=False, indent=2))
