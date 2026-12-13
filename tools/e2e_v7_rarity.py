"""v7 전설·환상 강조 E2E — 데스크톱 1440x900 / 모바일 390x844(터치)

검증 항목
 1) 1~9세대 1,025종의 전설(71)·환상(23) 분류가 카드 배지로 정확히 반영되는지
 2) 피커의 등급 필터(★ 전설 / ✦ 환상 / 일반) 동작과 모바일 레이아웃 무결성
 3) 팀 슬롯 · 프리뷰 카드의 전설/환상 강조 + TTS("전설, 뮤츠" / "환상, 뮤")
 4) 전투 아레나 오라 · HUD 배지 · 중계 멘트 + 콘솔 에러 0 + 프레임레이트
 5) v6(검색창 자동 포커스 없음) / v5(TTS) 회귀
"""
import json, threading, http.server, socketserver, time, os
from playwright.sync_api import sync_playwright

ROOT = '/workspace/pokemon-battle-sim'
PORT = 8147
URL = f'http://127.0.0.1:{PORT}/index.html?v=20261213b'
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
  return { tag: a ? a.tagName : null, id: a ? (a.id || '') : '', isSearch: !!(a && a.id === 'pickerSearch') };
}"""

FPS = """() => new Promise((res) => {
  let n = 0; const t0 = performance.now();
  function f() { n++; if (performance.now() - t0 < 1600) requestAnimationFrame(f); else res(+(n / ((performance.now() - t0) / 1000)).toFixed(1)); }
  requestAnimationFrame(f);
})"""


def search_card(pg, name):
    """피커에서 이름으로 검색해 카드의 등급 클래스/배지를 읽는다."""
    pg.locator('#pickerSearch').fill(name)
    pg.wait_for_timeout(220)
    return pg.evaluate("""() => {
      const c = document.querySelector('#pickerGrid .pick-card');
      if (!c) return null;
      return {
        id: +c.dataset.id, cls: c.className, rarity: c.dataset.rarity,
        badge: c.querySelector('.pc-badge') ? c.querySelector('.pc-badge').textContent.trim() : ''
      };
    }""")


def run(pg, label, out):
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(STUB)
    pg.set_default_timeout(20000)
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(900)

    checks = []

    def check(name, ok, got=''):
        checks.append({'step': name, 'ok': bool(ok), 'got': str(got)})

    # ---------- 1. 버전 ----------
    pg.locator('#startBtn').click()
    pg.wait_for_timeout(500)
    badge = pg.locator('.ver-badge').inner_text().strip()
    hero_ver = pg.evaluate("() => document.querySelector('.hero-scroll').textContent.trim()")
    check('헤더 버전 배지 v7', badge == 'v7', badge)
    check('인트로 버전 표기 v7', hero_ver.endswith('v7'), hero_ver)

    # ---------- 2. 피커 열기 / v6 회귀 ----------
    pg.evaluate("() => window.PBS.setMode(3)")
    pg.evaluate("() => window.PBS.go(3)")
    pg.wait_for_timeout(400)
    pg.locator('#teamA .slot.empty').first.click()
    pg.wait_for_timeout(450)
    act = pg.evaluate(ACTIVE)
    check('v6: 피커 열 때 검색창 자동 포커스 없음', not act['isSearch'] and act['tag'] != 'INPUT', json.dumps(act, ensure_ascii=False))
    check('등급 필터 칩 4종 표시', pg.locator('#rarityChips .chip').count() == 4,
          pg.locator('#rarityChips .chip').count())

    # ---------- 3. 등급 분류 정확성 (공식 PokeAPI 기준) ----------
    total = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    leg = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card.rarity-legendary').length")
    my = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card.rarity-mythical').length")
    check('전체 카드 = 1,025', total == 1025, total)
    check('전설 카드 = 71종', leg == 71, leg)
    check('환상 카드 = 23종', my == 23, my)
    check('전설+환상 외 일반 = 931종', total - leg - my == 931, total - leg - my)

    samples = [
        ('150', 150, 'legendary'), ('레쿠쟈', 384, 'legendary'), ('테라파고스', 1024, 'legendary'),
        ('151', 151, 'mythical'), ('아르세우스', 493, 'mythical'), ('1025', 1025, 'mythical'),
        ('피카츄', 25, 'normal'), ('리자몽', 6, 'normal'),
    ]
    for query, dex, want in samples:
        got = search_card(pg, query)
        ok = bool(got) and got['id'] == dex and got['rarity'] == want
        if want != 'normal':
            ok = ok and got['badge'] != ''
        else:
            ok = ok and got['badge'] == ''
        check(f'분류 확인 · #{dex} = {want}', ok, json.dumps(got, ensure_ascii=False))

    # 도감번호 검색은 정확히 1건
    search_card(pg, '151')
    names = pg.locator('#pickerGrid .pick-card .pc-name').all_inner_texts()
    check('도감번호 151 검색 = 뮤 1건', len(names) == 1 and names[0].strip() == '뮤', names[:5])

    # ---------- 4. 등급 필터 ----------
    pg.locator('#pickerSearch').fill('')
    pg.wait_for_timeout(280)
    pg.locator('#rarityChips .chip.rarity-chip.legendary').click()
    pg.wait_for_timeout(320)
    cnt_leg = pg.locator('#pickerCount').inner_text().strip()
    n_leg = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('★ 전설 필터 = 71마리', cnt_leg == '71마리' and n_leg == 71, f'{cnt_leg} / {n_leg}')
    names_leg = pg.locator('#pickerGrid .pick-card .pc-name').all_inner_texts()
    check('전설 필터 결과에 뮤츠·레쿠쟈 포함', '뮤츠' in [n.strip() for n in names_leg] and '레쿠쟈' in [n.strip() for n in names_leg], names_leg[:6])

    pg.locator('#rarityChips .chip.rarity-chip.mythical').click()
    pg.wait_for_timeout(320)
    cnt_my = pg.locator('#pickerCount').inner_text().strip()
    n_my = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('✦ 환상 필터 = 23마리', cnt_my == '23마리' and n_my == 23, f'{cnt_my} / {n_my}')

    pg.locator('#rarityChips .chip.rarity-chip.normal').click()
    pg.wait_for_timeout(320)
    n_norm = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('일반 필터 = 931마리', n_norm == 931, n_norm)

    # 세대 + 등급 교차 필터
    pg.locator('#rarityChips .chip.rarity-chip.legendary').click()
    pg.locator('#genChips .chip', has_text='1세대').first.click()
    pg.wait_for_timeout(320)
    n_cross = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card').length")
    check('1세대 + 전설 교차 필터 = 4마리', n_cross == 4, n_cross)
    pg.locator('#genChips .chip', has_text='전체 세대').first.click()
    pg.wait_for_timeout(250)

    # 모바일 레이아웃 무결성
    overflow = pg.evaluate("() => ({ doc: document.documentElement.scrollWidth, win: window.innerWidth })")
    check(f'{label}: 가로 스크롤 없음', overflow['doc'] <= overflow['win'] + 1, json.dumps(overflow))
    if label == 'mobile':
        pg.screenshot(path=f'{OUT_DIR}/v7_picker_mobile_legendary.png')
        box = pg.locator('#pickerGrid .pick-card').first.bounding_box()
        check('모바일 피커 카드 3열 그리드 폭 정상', box and box['width'] > 70, box)

    # 환상 필터 화면 스크린샷 (모바일 대표)
    pg.locator('#rarityChips .chip.rarity-chip.mythical').click()
    pg.wait_for_timeout(350)
    if label == 'mobile':
        pg.screenshot(path=f'{OUT_DIR}/v7_picker_mobile_mythical.png')
    pg.locator('#rarityChips .chip', has_text='전체 등급').first.click()
    pg.wait_for_timeout(250)

    # ---------- 5. 선택 → TTS / 슬롯 강조 ----------
    got = search_card(pg, '150')
    pg.locator('#pickerGrid .pick-card').first.click()
    pg.wait_for_timeout(350)
    spoken = pg.evaluate("() => window.__spoken.map(s => s.text)")
    check('v5 TTS: 전설 선택 시 "전설, 뮤츠"', spoken and spoken[-1] == '전설, 뮤츠', spoken[-3:])
    slot_cls = pg.locator('#teamA .slot').first.get_attribute('class')
    slot_txt = pg.locator('#teamA .slot').first.inner_text()
    check('팀 슬롯에 rarity-legendary 강조', 'rarity-legendary' in slot_cls, slot_cls)
    check('팀 슬롯에 전설 배지', '전설' in slot_txt, slot_txt.replace('\n', ' '))

    search_card(pg, '151')
    pg.locator('#pickerGrid .pick-card').first.click()
    pg.wait_for_timeout(350)
    spoken = pg.evaluate("() => window.__spoken.map(s => s.text)")
    check('v5 TTS: 환상 선택 시 "환상, 뮤"', spoken[-1] == '환상, 뮤', spoken[-3:])
    slot2 = pg.locator('#teamA .slot').nth(1)
    check('팀 슬롯에 rarity-mythical 강조', 'rarity-mythical' in slot2.get_attribute('class'), slot2.get_attribute('class'))
    check('팀 슬롯에 환상 배지', '환상' in slot2.inner_text(), slot2.inner_text().replace('\n', ' '))

    pg.locator('#pickerClose').click()
    pg.wait_for_timeout(250)

    # 검색창 자동 포커스 회귀(채워진 슬롯 재오픈)
    pg.locator('#teamA .slot.filled').first.click()
    pg.wait_for_timeout(400)
    act2 = pg.evaluate(ACTIVE)
    check('v6: 채워진 슬롯 재오픈에도 검색창 포커스 없음', not act2['isSearch'] and act2['tag'] != 'INPUT', json.dumps(act2, ensure_ascii=False))
    pg.locator('#pickerSearch').fill('')
    pg.locator('#pickerClose').click()
    pg.wait_for_timeout(250)

    # ---------- 6. 프리뷰 강조 ----------
    pg.evaluate("() => window.PBS.setTeams([150, 384, 151], [493, 25, 6])")
    pg.wait_for_timeout(200)
    pg.evaluate("() => window.PBS.go(4)")
    pg.wait_for_timeout(1100)
    pt = pg.evaluate("""() => ({
      leg: document.querySelectorAll('#previewTeams .pt-mon.rarity-legendary').length,
      my: document.querySelectorAll('#previewTeams .pt-mon.rarity-mythical').length,
      badges: document.querySelectorAll('#previewTeams .rarity-badge').length,
      wr: document.querySelector('#winRate').innerText.trim().length
    })""")
    check('프리뷰: 전설 2 + 환상 2 강조', pt['leg'] == 2 and pt['my'] == 2 and pt['badges'] == 4, json.dumps(pt, ensure_ascii=False))
    check('프리뷰 승률 분석 렌더 유지', pt['wr'] > 0, pt['wr'])
    pg.screenshot(path=f'{OUT_DIR}/v7_preview_{label}.png')

    # ---------- 7. 전투 아레나 ----------
    pg.locator('#startBattle').click()
    pg.wait_for_selector('#screenBattle.active', timeout=25000)
    pg.wait_for_timeout(2600)
    info = pg.evaluate("() => window.PBS.battle().info()")
    rar = {f['n']: f['r'] for f in info['rarity']}
    check('아레나 참가자 전설/환상 판정', rar.get('뮤츠') == 'legendary' and rar.get('레쿠쟈') == 'legendary'
          and rar.get('뮤') == 'mythical' and rar.get('아르세우스') == 'mythical'
          and rar.get('피카츄') is None, json.dumps(rar, ensure_ascii=False))
    check('아레나 HUD 전설/환상 배지 4개', info['rarityHud']['badges'] == 4, json.dumps(info['rarityHud']))
    check('로스터 전설/환상 배지 4개', info['rarityHud']['roster'] == 4, json.dumps(info['rarityHud']))
    cast = pg.evaluate("() => [...document.querySelectorAll('#castLines .cast-line span')].map(e => e.textContent)")
    check('중계에 전설·환상 등장 멘트', any(('전설' in t or '환상' in t) for t in cast), cast)
    pg.screenshot(path=f'{OUT_DIR}/v7_arena_{label}.png')

    # 오라가 실제로 그려지는지: 캔버스 픽셀에 금빛/보라 계열이 존재하는지 확인
    pix = pg.evaluate("""() => {
      const c = document.querySelector('#arenaCanvas');
      const ctx = c.getContext('2d');
      const d = ctx.getImageData(0, 0, c.width, c.height).data;
      let gold = 0, violet = 0, lit = 0;
      for (let i = 0; i < d.length; i += 4 * 7) {
        const r = d[i], g = d[i + 1], b = d[i + 2], a = d[i + 3];
        if (a < 30) continue;
        lit++;
        if (r > 180 && g > 140 && b < 150 && r - b > 45) gold++;
        if (r > 120 && b > 150 && b - g > 30) violet++;
      }
      return { gold, violet, lit };
    }""")
    check('아레나 캔버스에 금빛(전설) 오라 픽셀 존재', pix['gold'] > 20, json.dumps(pix))
    check('아레나 캔버스에 보라(환상) 오라 픽셀 존재', pix['violet'] > 20, json.dumps(pix))

    # 프레임레이트: 같은 전투에서 오라 ON/OFF 를 번갈아 3회씩 재고 중앙값 비교
    def fps_with(on):
        pg.evaluate("(on) => { window.PBS.battle().auraOn = on; }", on)
        pg.wait_for_timeout(350)
        return pg.evaluate(FPS)

    on_runs, off_runs = [], []
    for _ in range(3):
        on_runs.append(fps_with(True))
        off_runs.append(fps_with(False))
    med = lambda a: sorted(a)[len(a) // 2]
    fps_on, fps_off = med(on_runs), med(off_runs)
    check(f'{label}: 오라 ON fps ≥ OFF의 70%', fps_on >= fps_off * .7,
          f'on {on_runs} / off {off_runs}')
    check(f'{label}: 아레나 fps 하한(헤드리스 소프트웨어 렌더 기준) ≥ 8', fps_on >= 8, fps_on)

    # 배속 · 스킵 → 결과 (기존 흐름 회귀)
    pg.evaluate("(on) => { window.PBS.battle().auraOn = on; }", True)
    pg.locator('#speedGroup button[data-speed="2"]').click()
    pg.wait_for_timeout(250)
    pg.locator('#battleSkip').click()
    pg.wait_for_timeout(1600)
    res = pg.evaluate("() => ({ shown: document.querySelector('#resultOverlay').classList.contains('show'), title: document.querySelector('#winnerTitle').innerText.trim() })")
    check('배틀 결과 화면 표시(회귀)', res['shown'] and len(res['title']) > 0, json.dumps(res, ensure_ascii=False))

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

with open(f'{OUT_DIR}/v7_e2e_result.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(json.dumps({k: {'pass': f"{v['passCount']}/{v['total']}", 'failed': v['failed'],
                      'errorCount': v['errorCount'], 'errors': v['errors']} for k, v in out.items()},
                 ensure_ascii=False, indent=2))
