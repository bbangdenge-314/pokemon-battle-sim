"""v5 한글 읽어주기(TTS) E2E — 데스크톱 · 모바일(터치)에서 실제 UI를 눌러 speak() 전달 문장 검증"""
import json, re, threading, functools, http.server, socketserver, time
from playwright.sync_api import sync_playwright

ROOT = '/workspace/pokemon-battle-sim'
PORT = 8137
URL = f'http://127.0.0.1:{PORT}/index.html?v=20261209a'

class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)
    def log_message(self, *a): pass


class Server(socketserver.TCPServer):
    allow_reuse_address = True


def serve():
    with Server(('127.0.0.1', PORT), Quiet) as httpd:
        httpd.serve_forever()

STUB = r"""
(() => {
  const spoken = [];
  class FakeUtterance {
    constructor(text) {
      this.text = text; this.lang = ''; this.rate = 1; this.pitch = 1; this.volume = 1; this.voice = null;
      this.onstart = null; this.onend = null; this.onerror = null;
    }
  }
  const synth = {
    speaking: false, pending: false, paused: false,
    speak(u) { spoken.push({ text: u.text, lang: u.lang, rate: u.rate, pitch: u.pitch, voice: u.voice ? u.voice.name : null, at: Date.now() }); if (u.onstart) u.onstart(); },
    cancel() {},
    pause() {}, resume() {},
    getVoices() { return [{ name: 'Test Korean', lang: 'ko-KR', localService: true, default: true }]; },
    addEventListener() {}, removeEventListener() {},
    onvoiceschanged: null
  };
  try { Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true }); }
  catch (e) { window.speechSynthesis = synth; }
  try { Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: FakeUtterance, configurable: true }); }
  catch (e) { window.SpeechSynthesisUtterance = FakeUtterance; }
  window.__spoken = spoken;
})();
"""

def spoken_last(pg):
    return pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1] : null")

def run(pg, label, out):
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(STUB)
    pg.set_default_timeout(10000)
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(900)

    checks = []
    def check(name, expect):
        last = spoken_last(pg)
        got = last['text'] if last else None
        ok = got == expect
        checks.append({'step': name, 'expect': expect, 'got': got, 'ok': ok})
        return ok

    def click(sel, name, expect, nth=0):
        pg.locator(sel).nth(nth).click()
        pg.wait_for_timeout(160)
        check(name, expect)

    # 인트로
    click('#startBtn', '인트로: 배틀 시작', '배틀 시작')
    # STEP1 대결 방식
    click('.mode-card[data-mode="2"]', '대결 방식 2대2', '2 대 2 배틀')
    click('#navNext', '다음 → 장소', '다음')
    # STEP2 장소
    pg.wait_for_timeout(300)
    click('.stage-card[data-stage="beach"]', '장소: 해변', '해변')
    click('#navNext', '다음 → 날씨', '다음')
    # STEP3 날씨
    pg.wait_for_timeout(300)
    click('.weather-card[data-weather="rain"]', '날씨: 비', '비 날씨')
    click('#navNext', '다음 → 포켓몬', '다음')
    pg.wait_for_timeout(400)

    # STEP4 슬롯 열기
    click('#teamA .slot.empty', '빈 슬롯 클릭', '내 팀 1번째 포켓몬 고르기')
    pg.wait_for_timeout(300)
    click('#genChips .chip >> text=1세대', '세대 1세대', '1세대')
    pg.wait_for_timeout(250)
    click('#typeChips .chip.type >> text=불꽃', '타입 불꽃', '불꽃 타입')
    pg.wait_for_timeout(250)
    name = pg.locator('#pickerGrid .pick-card .pc-name').first.inner_text().strip()
    pg.locator('#pickerGrid .pick-card').first.click()
    pg.wait_for_timeout(250)
    check('포켓몬 선택: ' + name, name)

    # 자동 다음 칸 → 랜덤 / 전체 타입
    click('#typeChips .chip >> text=전체 타입', '전체 타입', '전체 타입')
    click('#genChips .chip >> text=전체 세대', '전체 세대', '전체 세대')
    # 랜덤으로 2번째 채우기 (이름 읽기) — 2번째까지 차면 피커 자동 닫힘
    pg.locator('#pickerRandom').click()
    pg.wait_for_timeout(300)
    last = spoken_last(pg)
    checks.append({'step': '랜덤 픽: 이름 읽기', 'expect': '포켓몬 이름', 'got': last['text'] if last else None,
                   'ok': bool(last and last['text'] and len(last['text']) >= 2)})
    # 채워진 슬롯을 다시 눌러 바꾸기 안내 + 닫기
    if pg.locator('#picker').evaluate("el => el.classList.contains('show')"):
        pg.locator('#pickerClose').click()
        pg.wait_for_timeout(150)
    click('#teamA .slot.filled', '채워진 슬롯 클릭', '내 팀 1번째 포켓몬 바꾸기')
    pg.wait_for_timeout(250)
    click('#pickerClose', '피커 닫기', '닫기')

    # 팀 완성 (UI 클릭으로 채우기)
    pg.evaluate("([A,B]) => window.PBS.setTeams(A,B)", [[25, 6], [9, 3]])
    pg.wait_for_timeout(200)
    pg.evaluate("() => window.PBS.go(4)")
    pg.wait_for_timeout(700)
    click('#matchupTabs button', '프리뷰 2번째 탭', '2번째 포켓몬', nth=1)

    # 전투 시작
    click('#startBattle', '전투 시작', '전투 시작!')
    pg.wait_for_selector('#screenBattle.active', timeout=15000)
    pg.wait_for_timeout(1200)
    click('#speedGroup button[data-speed="2"]', '배속 2배속', '2배속')
    click('#pauseBtn', '일시정지', '일시정지')
    click('#pauseBtn', '계속', '계속')
    click('#battleSkip', '결과 바로 보기', '결과 바로 보기')
    pg.wait_for_timeout(1200)
    click('#againBtn', '다시 배틀', '다시 배틀')
    pg.wait_for_timeout(1200)
    # 설정 화면으로 돌아가 토글 확인
    click('#battleQuit', '설정으로 돌아가기', '설정으로 돌아가기')
    pg.wait_for_timeout(600)

    # 토글 OFF → 무발화
    click('#ttsBtn', '토글 끄기 안내', '읽어주기를 껐어요')
    off_state = pg.evaluate("() => ({ ls: localStorage.getItem('pbs-tts'), on: document.querySelector('#ttsBtn').classList.contains('on'), pressed: document.querySelector('#ttsBtn').getAttribute('aria-pressed') })")
    n_before = pg.evaluate("() => window.__spoken.length")
    pg.locator('#clearBoth').click()
    pg.wait_for_timeout(250)
    n_after = pg.evaluate("() => window.__spoken.length")
    checks.append({'step': '끔 상태: 무발화', 'expect': '증가 0', 'got': str(n_after - n_before), 'ok': n_after == n_before})

    # 토글 ON → 발화 재개
    click('#ttsBtn', '토글 켜기 안내', '읽어주기를 켰어요')
    click('#randomBoth', '켠 뒤 랜덤 팀 채우기', '랜덤 팀 채우기')

    # 새로고침 후 꺼짐 유지 확인
    pg.click('#ttsBtn'); pg.wait_for_timeout(200)
    ls_off = pg.evaluate("() => localStorage.getItem('pbs-tts')")
    pg.reload(wait_until='load'); pg.wait_for_timeout(700)
    reload_state = pg.evaluate("() => ({ on: document.querySelector('#ttsBtn').classList.contains('on'), pressed: document.querySelector('#ttsBtn').getAttribute('aria-pressed'), txt: document.querySelector('#ttsBtn').innerText.trim() })")
    n0 = pg.evaluate("() => window.__spoken.length")
    pg.locator('#startBtn').click(); pg.wait_for_timeout(300)
    n1 = pg.evaluate("() => window.__spoken.length")
    checks.append({'step': '새로고침 후 꺼짐 유지 + 무발화', 'expect': 'on=false & 0', 'got': json.dumps({'state': reload_state, 'added': n1 - n0}, ensure_ascii=False),
                   'ok': reload_state['on'] is False and reload_state['pressed'] == 'false' and n1 == n0})

    # 레이아웃: 헤더 겹침/가로 스크롤
    pg.evaluate("() => localStorage.setItem('pbs-tts','on')")
    pg.reload(wait_until='load'); pg.wait_for_timeout(700)
    pg.locator('#startBtn').click(); pg.wait_for_timeout(500)
    layout = pg.evaluate("""() => {
      const r = (s) => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),r:Math.round(b.right),b:Math.round(b.bottom)}; };
      const a = r('#ttsBtn'), s = r('#soundBtn'), br = r('#brandHome'), st = r('.stepper');
      const overlap = (p,q) => !!(p&&q) && p.x < q.r && q.x < p.r && p.y < q.b && q.y < p.b;
      return {
        tts:a, sound:s, brand:br, stepper:st,
        overlaps: { 'tts-sound': overlap(a,s), 'tts-brand': overlap(a,br), 'tts-stepper': overlap(a,st), 'brand-sound': overlap(br,s) },
        scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
        ttsVisible: !!a && a.w > 0 && a.h > 0 && a.r <= window.innerWidth + 1
      };
    }""")
    out['layout_' + label] = layout
    checks.append({'step': '레이아웃: 겹침 없음', 'expect': 'no overlap', 'got': json.dumps(layout['overlaps']),
                   'ok': not any(layout['overlaps'].values()) and layout['ttsVisible']})
    checks.append({'step': '가로 스크롤 없음', 'expect': 'scrollW<=innerW+1', 'got': f"{layout['scrollW']} / {layout['innerW']}",
                   'ok': layout['scrollW'] <= layout['innerW'] + 1})

    # 스크린샷 (설정 · 피커)
    pg.screenshot(path=f'/workspace/downloads/pokemon-battle-sim/v5_setup_{label}.png')
    pg.evaluate("() => window.PBS.go(3)")
    pg.wait_for_timeout(300)
    pg.locator('#teamA .slot.empty').first.click()
    pg.wait_for_timeout(500)
    pg.screenshot(path=f'/workspace/downloads/pokemon-battle-sim/v5_picker_{label}.png')

    out[label] = {
        'checks': checks,
        'failed': [c for c in checks if not c['ok']],
        'errors': errs[:8],
        'errorCount': len(errs),
        'langs': sorted(set(x['lang'] for x in pg.evaluate("() => window.__spoken"))),
        'voice': (pg.evaluate("() => window.__spoken")[-1]['voice'] if pg.evaluate("() => window.__spoken") else None),
        'toggleOffState': off_state,
        'lsOff': ls_off,
        'reloadState': reload_state,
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
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=touch, device_scale_factor=2 if mobile else 1)
        pg = ctx.new_page()
        run(pg, label, out)
        ctx.close()
    b.close()

with open('/workspace/downloads/pokemon-battle-sim/v5_e2e_result.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
summary = {}
for k, v in out.items():
    if isinstance(v, dict) and 'checks' in v:
        summary[k] = {'failed': v['failed'], 'errorCount': v['errorCount'], 'errors': v['errors'], 'langs': v['langs'], 'voice': v['voice'],
                      'toggleOffState': v['toggleOffState'], 'reloadState': v['reloadState']}
    else:
        summary[k] = v
print(json.dumps(summary, ensure_ascii=False, indent=2))
