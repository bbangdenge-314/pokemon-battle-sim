"""v6 검색창 자동 포커스 제거 E2E — 데스크톱 · 모바일(has_touch)에서
포켓몬 선택 모달을 열었을 때 activeElement가 검색 input이 아닌지,
검색은 직접 탭했을 때만 동작하는지, 나머지 흐름(필터·선택·TTS·배틀)이 정상인지 검증."""
import json, threading, functools, http.server, socketserver, time, os
from playwright.sync_api import sync_playwright

ROOT = '/workspace/pokemon-battle-sim'
PORT = 8141
URL = f'http://127.0.0.1:{PORT}/index.html?v=20261213a'
OUT_DIR = '/workspace/downloads/pokemon-battle-sim'
os.makedirs(OUT_DIR, exist_ok=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass


class Server(socketserver.TCPServer):
    allow_reuse_address = True


def serve():
    with Server(('127.0.0.1', PORT), Quiet) as httpd:
        httpd.serve_forever()


STUB = r"""
(() => {
  const spoken = [];
  class FakeUtterance {
    constructor(text) { this.text = text; this.lang = ''; this.onstart = null; this.onend = null; this.onerror = null; }
  }
  const synth = {
    speaking: false, pending: false, paused: false,
    speak(u) { spoken.push({ text: u.text, lang: u.lang, at: Date.now() }); if (u.onstart) u.onstart(); },
    cancel() {}, pause() {}, resume() {},
    getVoices() { return [{ name: 'Test Korean', lang: 'ko-KR', localService: true, default: true }]; },
    addEventListener() {}, removeEventListener() {}, onvoiceschanged: null
  };
  try { Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true }); }
  catch (e) { window.speechSynthesis = synth; }
  try { Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: FakeUtterance, configurable: true }); }
  catch (e) { window.SpeechSynthesisUtterance = FakeUtterance; }
  window.__spoken = spoken;
})();
"""

ACTIVE = """() => {
  const a = document.activeElement;
  return { tag: a ? a.tagName : null, id: a ? (a.id || '') : '', cls: a ? (a.className && a.className.baseVal !== undefined ? a.className.baseVal : a.className) : '',
           isSearch: !!(a && a.id === 'pickerSearch') };
}"""


def run(pg, label, out):
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(STUB)
    pg.set_default_timeout(15000)
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(900)

    checks = []

    def check(name, ok, got=''):
        checks.append({'step': name, 'ok': bool(ok), 'got': str(got)})

    # --- 0. 버전 배지 v6 ---
    pg.locator('#startBtn').click()
    pg.wait_for_timeout(500)
    badge = pg.locator('.ver-badge').inner_text().strip()
    check('헤더 버전 배지 = v6', badge == 'v6', badge)
    hero_ver = pg.evaluate("() => document.querySelector('.hero-scroll').textContent.trim()")
    check('인트로 버전 표기 v6', hero_ver.endswith('v6'), hero_ver)

    # --- 1. STEP4 이동 ---
    pg.evaluate("() => window.PBS.setMode(3)")
    pg.evaluate("() => window.PBS.go(3)")
    pg.wait_for_timeout(500)

    # --- 2. 빈 슬롯 클릭 → 모달 열기, 자동 포커스 없음 ---
    pg.locator('#teamA .slot.empty').first.click()
    pg.wait_for_timeout(60)
    early = pg.evaluate(ACTIVE)
    pg.wait_for_timeout(400)  # 예전 setTimeout(80ms) 이후 시점까지 확인
    a1 = pg.evaluate(ACTIVE)
    shown = pg.locator('#picker').evaluate("el => el.classList.contains('show')")
    search_val = pg.locator('#pickerSearch').input_value()
    check('피커 모달 열림', shown, shown)
    check('열자마자 검색창 포커스 없음(60ms)', not early['isSearch'] and early['tag'] != 'INPUT', json.dumps(early, ensure_ascii=False))
    check('열린 뒤 검색창 포커스 없음(460ms)', not a1['isSearch'] and a1['tag'] != 'INPUT', json.dumps(a1, ensure_ascii=False))
    check('검색창 값 비어 있음', search_val == '', search_val)
    check('피커 그리드 스크롤 맨 위', pg.evaluate("() => document.querySelector('#pickerGrid').scrollTop") == 0,
          pg.evaluate("() => document.querySelector('#pickerGrid').scrollTop"))

    # --- 3. 포커스 없이 키보드 입력해도 검색창에 들어가지 않음 ---
    pg.keyboard.type('pikachu')
    pg.wait_for_timeout(200)
    check('포커스 없이 타이핑해도 검색창 무입력', pg.locator('#pickerSearch').input_value() == '',
          pg.locator('#pickerSearch').input_value())
    total = pg.locator('#pickerCount').inner_text().strip()
    check('타이핑 후에도 전체 목록 유지', total.endswith('마리') and total.replace(',', '').replace('마리', '') == '1025', total)

    # --- 4. 검색창을 직접 탭해야 포커스·검색 ---
    pg.locator('#pickerSearch').click()
    pg.wait_for_timeout(150)
    af = pg.evaluate(ACTIVE)
    check('직접 탭하면 검색창 포커스', af['isSearch'], json.dumps(af, ensure_ascii=False))
    pg.locator('#pickerSearch').type('피카츄', delay=40)
    pg.wait_for_timeout(350)
    cnt = pg.locator('#pickerCount').inner_text().strip()
    names = pg.locator('#pickerGrid .pick-card .pc-name').all_inner_texts()
    check('한글 검색 필터 동작', cnt == '1마리' and names and names[0].strip() == '피카츄', f'{cnt} / {names[:3]}')

    # 도감번호 검색
    pg.locator('#pickerSearch').fill('25')
    pg.wait_for_timeout(300)
    cnt25 = pg.locator('#pickerCount').inner_text().strip()
    n25 = pg.locator('#pickerGrid .pick-card .pc-name').first.inner_text().strip()
    check('도감번호 검색 동작', cnt25 == '1마리' and n25 == '피카츄', f'{cnt25} / {n25}')

    # 영어 검색
    pg.locator('#pickerSearch').fill('charizard')
    pg.wait_for_timeout(300)
    en_name = pg.locator('#pickerGrid .pick-card .pc-name').first.inner_text().strip()
    check('영어 검색 동작', en_name == '리자몽', en_name)

    # --- 5. 검색 상태에서 카드 선택 → 슬롯 배치 + TTS 읽기 ---
    pg.locator('#pickerGrid .pick-card').first.click()
    pg.wait_for_timeout(350)
    slot_txt = pg.locator('#teamA .slot').first.inner_text()
    last = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1].text : null")
    check('카드 선택 → 슬롯에 리자몽 배치', '리자몽' in slot_txt, slot_txt.replace('\n', ' '))
    check('선택 시 이름 한글 읽기(TTS 유지)', last == '리자몽', last)
    # 검색어를 지우고 전체 목록 복귀
    pg.locator('#pickerSearch').fill('')
    pg.wait_for_timeout(300)

    # --- 6. 필터 칩(세대·타입) 정상 ---
    pg.locator('#genChips .chip', has_text='1세대').first.click()
    pg.wait_for_timeout(300)
    gen_cnt = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('1세대 필터 = 151마리', gen_cnt == 151, gen_cnt)
    pg.locator('#typeChips .chip.type', has_text='불꽃').first.click()
    pg.wait_for_timeout(300)
    fire_cnt = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('1세대+불꽃 필터 동작', 0 < fire_cnt < 151, fire_cnt)
    pg.locator('#genChips .chip', has_text='전체 세대').first.click()
    pg.locator('#typeChips .chip', has_text='전체 타입').first.click()
    pg.wait_for_timeout(300)
    all_cnt = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('필터 초기화 = 1,025마리', all_cnt == 1025, all_cnt)

    # --- 7. 채워진 슬롯 다시 열기 → 여전히 자동 포커스 없음 ---
    if pg.locator('#picker').evaluate("el => el.classList.contains('show')"):
        pg.locator('#pickerClose').click()
        pg.wait_for_timeout(250)
    pg.locator('#teamA .slot.filled').first.click()
    pg.wait_for_timeout(500)
    a2 = pg.evaluate(ACTIVE)
    check('채워진 슬롯 재오픈: 검색창 포커스 없음', not a2['isSearch'] and a2['tag'] != 'INPUT', json.dumps(a2, ensure_ascii=False))
    pg.locator('#pickerClose').click()
    pg.wait_for_timeout(250)

    # --- 8. 스크린샷 ---
    pg.evaluate("() => window.PBS.go(3)")
    pg.wait_for_timeout(300)
    pg.locator('#teamA .slot.empty').first.click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=f'{OUT_DIR}/v6_picker_{label}.png')
    pg.locator('#pickerClose').click()
    pg.wait_for_timeout(200)
    pg.screenshot(path=f'{OUT_DIR}/v6_setup_{label}.png')

    # --- 9. 핵심 흐름 회귀: 프리뷰 → 배틀 → 결과 ---
    pg.evaluate("() => window.PBS.setTeams([25, 6, 9], [3, 94, 149])")
    pg.wait_for_timeout(250)
    pg.evaluate("() => window.PBS.go(4)")
    pg.wait_for_timeout(900)
    radar = pg.evaluate("() => !!document.querySelector('#winRate') && document.querySelector('#winRate').innerText.trim().length > 0")
    check('프리뷰 승률 분석 렌더', radar, radar)
    pg.locator('#startBattle').click()
    pg.wait_for_selector('#screenBattle.active', timeout=20000)
    pg.wait_for_timeout(1500)
    pg.locator('#speedGroup button[data-speed="2"]').click()
    pg.wait_for_timeout(200)
    pg.locator('#battleSkip').click()
    pg.wait_for_timeout(1500)
    res = pg.evaluate("() => ({ shown: document.querySelector('#resultOverlay').classList.contains('show'), title: document.querySelector('#winnerTitle').innerText.trim() })")
    check('배틀 결과 화면 표시', res['shown'] and len(res['title']) > 0, json.dumps(res, ensure_ascii=False))

    out[label] = {
        'checks': checks,
        'failed': [c for c in checks if not c['ok']],
        'passCount': len([c for c in checks if c['ok']]),
        'total': len(checks),
        'errors': errs[:8],
        'errorCount': len(errs),
    }
    return out[label]


threading.Thread(target=serve, daemon=True).start()
time.sleep(0.6)

out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for label, vp, mobile, touch in [
        ('desktop', {'width': 1440, 'height': 900}, False, False),
        ('mobile', {'width': 390, 'height': 844}, True, True),
    ]:
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=touch,
                            device_scale_factor=2 if mobile else 1)
        pg = ctx.new_page()
        try:
            run(pg, label, out)
        finally:
            ctx.close()
    b.close()

with open(f'{OUT_DIR}/v6_e2e_result.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(json.dumps({k: {'pass': f"{v['passCount']}/{v['total']}", 'failed': v['failed'],
                      'errorCount': v['errorCount'], 'errors': v['errors']} for k, v in out.items()},
                 ensure_ascii=False, indent=2))
