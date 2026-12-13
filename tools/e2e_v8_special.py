"""v8 특수 기술 E2E — 데스크톱 1440x900 / 모바일 390x844(터치)

검증 항목
 1) 능력치·상성 시뮬레이션: 종족값 우위(뮤츠 vs 잉어킹 등), 상성(물 vs 불꽃) 우세,
    -NaN / undefined 데미지 0건
 2) 일반 기술 → 게이지 충전(3회) → 특수 기술 발동, HUD·캔버스 게이지 표시
 3) 컷인: 전투 정지 · 포켓몬 일러스트/이름/기술명 표시 · ko-KR 음성 호출 · 종료 후 재개/데미지
 4) 기술 애니메이션 레이어(타입별) 동작 + 프레임레이트
 5) v5(TTS)·v6(검색창 포커스 없음)·v7(전설/환상 강조) 회귀, 콘솔 에러 0
"""
import json, threading, http.server, socketserver, time, os
from playwright.sync_api import sync_playwright

ROOT = '/workspace/pokemon-battle-sim'
PORT = 8180
URL = f'http://127.0.0.1:{PORT}/index.html?v=20261213c'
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
  function f() { n++; if (performance.now() - t0 < 1500) requestAnimationFrame(f); else res(+(n / ((performance.now() - t0) / 1000)).toFixed(1)); }
  requestAnimationFrame(f);
})"""

STATS_JS = r"""() => {
  const { ArenaBattle } = window.__ARENA__;
  const duel = (a, b, runs = 20) => {
    let win = 0, draw = 0, durs = [], nan = 0, bad = 0;
    for (let i = 0; i < runs; i++) {
      const bd = new ArenaBattle({ teamA: [a], teamB: [b], weather: 'clear', seed: 1013 + i * 7919 });
      const r = bd.runHeadless(6000);
      if (r.winner === 'A') win++; else if (r.winner === 'draw') draw++;
      durs.push(+r.duration.toFixed(1));
      for (const e of bd.events) {
        if (e.t === 'hit' && (!Number.isFinite(e.amount) || e.amount === null)) bad++;
        if (JSON.stringify(e).includes('NaN')) nan++;
      }
    }
    return { win, draw, runs, durMin: Math.min(...durs), durMax: Math.max(...durs), nan, bad };
  };
  // 3v3 랜덤 난투에서 NaN/undefined 스캔
  let nan3 = 0, bad3 = 0, sp3 = 0, spHit = 0;
  for (let i = 0; i < 18; i++) {
    const ids = []; for (let k = 0; k < 6; k++) ids.push(1 + Math.floor(Math.random() * 1025));
    const bd = new ArenaBattle({ teamA: ids.slice(0, 3), teamB: ids.slice(3), weather: 'rain', seed: 555 + i * 37 });
    bd.runHeadless(6000);
    for (const e of bd.events) {
      if (e.t === 'hit' && (!Number.isFinite(e.amount) || e.amount === null)) bad3++;
      if (JSON.stringify(e).includes('NaN')) nan3++;
      if (e.t === 'special') sp3++;
      if (e.t === 'hit' && e.special) spHit++;
    }
  }
  return {
    mewtwo_vs_karp: duel(150, 129),
    karp_vs_mewtwo: duel(129, 150),
    water_vs_fire: duel(9, 6),
    fire_vs_water: duel(6, 9),
    grass_vs_electric: duel(3, 25),
    electric_vs_grass: duel(25, 3),
    arceus_vs_pikachu: duel(493, 25),
    pikachu_vs_arceus: duel(25, 493),
    random3: { nan: nan3, bad: bad3, specials: sp3, specialHits: spHit }
  };
}"""


def run(pg, label, out):
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(STUB)
    pg.set_default_timeout(25000)
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(900)

    checks = []

    def check(name, ok, got=''):
        checks.append({'step': name, 'ok': bool(ok), 'got': str(got)})

    # ---------- 1. 버전 ----------
    pg.locator('#startBtn').click()
    pg.wait_for_timeout(400)
    badge = pg.locator('.ver-badge').inner_text().strip()
    hero_ver = pg.evaluate("() => document.querySelector('.hero-scroll').textContent.trim()")
    check('헤더 버전 배지 v8', badge == 'v8', badge)
    check('인트로 버전 표기 v8', hero_ver.endswith('v8'), hero_ver)
    q = pg.evaluate("""() => ({
      css: [...document.querySelectorAll('link[rel=stylesheet]')].map(l=>l.getAttribute('href')).join(','),
      js: [...document.querySelectorAll('script[src]')].map(s=>s.getAttribute('src')).join(',')
    })""")
    check('정적 리소스 쿼리 ?v=20261213c', '?v=20261213c' in q['css'] and '?v=20261213c' in q['js'], json.dumps(q))

    # ---------- 2. 능력치 · 상성 시뮬레이션 (데스크톱에서 1회) ----------
    if label == 'desktop':
        st = pg.evaluate(STATS_JS)
        m = st['mewtwo_vs_karp']
        check('능력치: 뮤츠 vs 잉어킹 20판 전승(19+)', m['win'] >= 19, json.dumps(m))
        check('능력치: 잉어킹 → 뮤츠 역방향 1승 이하', st['karp_vs_mewtwo']['win'] <= 1, json.dumps(st['karp_vs_mewtwo']))
        check('상성: 거북왕(물) vs 리자몽(불) 15승+', st['water_vs_fire']['win'] >= 15, json.dumps(st['water_vs_fire']))
        check('상성: 리자몽 → 거북왕 5승 이하', st['fire_vs_water']['win'] <= 5, json.dumps(st['fire_vs_water']))
        check('상성: 이상해꽃(풀) vs 피카츄(전기) 14승+', st['grass_vs_electric']['win'] >= 14, json.dumps(st['grass_vs_electric']))
        check('능력치: 아르세우스(720) vs 피카츄(320) 19승+', st['arceus_vs_pikachu']['win'] >= 19, json.dumps(st['arceus_vs_pikachu']))
        r3 = st['random3']
        check('데미지 NaN 0건 (랜덤 3v3 18판)', r3['nan'] == 0 and r3['bad'] == 0, json.dumps(r3))
        check('헤드리스에서도 특수 기술 발동/피해', r3['specials'] > 0 and r3['specialHits'] > 0, json.dumps(r3))

    # ---------- 3. 팀 구성 → 전투 ----------
    # v5 회귀: 팀 슬롯 TTS (뮤츠를 팀에서 빼고 선택해야 카드 클릭 가능)
    pg.evaluate("() => window.PBS.setTeams([25, 6, 3], [9, 94, 445])")
    pg.evaluate("() => window.PBS.go(3)")
    pg.wait_for_timeout(300)
    pg.locator('#teamA .slot').first.click()
    pg.wait_for_timeout(400)
    act = pg.evaluate(ACTIVE)
    check('v6 회귀: 피커 열 때 검색창 자동 포커스 없음', not act['isSearch'] and act['tag'] != 'INPUT', json.dumps(act, ensure_ascii=False))
    pg.locator('#pickerSearch').fill('150')
    pg.wait_for_timeout(260)
    pg.locator('#pickerGrid .pick-card').first.click()
    pg.wait_for_timeout(350)
    spoken = pg.evaluate("() => window.__spoken.map(s => s.text)")
    check('v5 회귀: 전설 선택 TTS "전설, 뮤츠"', spoken and spoken[-1] == '전설, 뮤츠', spoken[-3:])
    if pg.locator('#picker').get_attribute('aria-hidden') == 'false':
        pg.locator('#pickerClose').click()
        pg.wait_for_timeout(200)
    pg.evaluate("() => window.PBS.setTeams([6, 150, 25], [9, 94, 445])")
    pg.evaluate("() => window.PBS.go(4)")
    pg.wait_for_timeout(900)
    pt = pg.evaluate("""() => ({
      leg: document.querySelectorAll('#previewTeams .pt-mon.rarity-legendary').length,
      my: document.querySelectorAll('#previewTeams .pt-mon.rarity-mythical').length,
      badges: document.querySelectorAll('#previewTeams .rarity-badge').length
    })""")
    check('v7 회귀: 프리뷰 전설/환상 강조', pt['leg'] == 1 and pt['my'] == 0 and pt['badges'] == 1, json.dumps(pt, ensure_ascii=False))

    # ---------- 4. 전투 시작 ----------
    pg.locator('#startBattle').click()
    pg.wait_for_selector('#screenBattle.active', timeout=25000)
    pg.wait_for_timeout(700)
    pg.locator('#speedGroup button[data-speed="2"]').click()
    pg.wait_for_timeout(200)

    # HUD 게이지 (데스크톱은 team-hud 표시, 모바일은 캔버스 핍)
    hud = pg.evaluate("""() => ({
      rows: document.querySelectorAll('#teamHudA .th-row, #teamHudB .th-row').length,
      pips: document.querySelectorAll('#teamHudA .th-sp i, #teamHudB .th-sp i').length,
      readyRows: document.querySelectorAll('.th-row.sp-ready').length
    })""")
    if label == 'desktop':
        check('HUD 팀 목록에 특수 게이지 핍 6줄×3칸', hud['rows'] == 6 and hud['pips'] >= 18, json.dumps(hud))

    # 게이지 충전 확인 (일반 기술 사용 → charge 증가)
    cap = pg.evaluate("() => window.PBS.battle().info().casts")
    charge_seen = False
    t0 = time.time()
    while time.time() - t0 < 8 and not charge_seen:
        pg.wait_for_timeout(150)
        sp = pg.evaluate("() => window.PBS.battle().info().specials")
        if sp and any(s['charge'] > 0 for s in sp):
            charge_seen = True
    check('일반 기술 사용으로 특수 게이지 충전', charge_seen, 'charge seen')

    # ---------- 5. 컷인 대기 ----------
    cut = None
    t0 = time.time()
    max_simul = 0
    while time.time() - t0 < 30:
        stt = pg.evaluate("""() => {
          const b = window.PBS.battle(); const i = b.info();
          return { active: i.cutin.active, n: document.querySelectorAll('#cutin.show').length, time: i.time, sp: i.specialCount, kinds: b.fxList.map(f=>f.fx) };
        }""")
        max_simul = max(max_simul, stt['n'])
        if stt['active']:
            cut = stt
            break
        pg.wait_for_timeout(70)
    check('컷인 오버레이 등장(자동 발동)', bool(cut), 'cutin appeared' if cut else 'timeout 30s')
    check('컷인은 한 번에 하나만 표시', max_simul <= 1, max_simul)

    if cut:
        # 전투 정지 확인
        t1 = pg.evaluate("() => window.PBS.battle().battle.time")
        pg.wait_for_timeout(450)
        t2 = pg.evaluate("() => window.PBS.battle().battle.time")
        check('컷인 중 전투 시간 정지', abs(t1 - t2) < 0.005, f'{t1} → {t2}')

        dom = pg.evaluate("""() => {
          const img = document.querySelector('#ciImg');
          const stage = document.querySelector('.ci-stage').getBoundingClientRect();
          return {
            mon: document.querySelector('#ciMon').textContent.trim(),
            move: document.querySelector('#ciMove').textContent.trim(),
            type: document.querySelector('#ciType').textContent.trim(),
            badge: document.querySelector('#ciBadge').textContent.trim(),
            imgSrc: (img.currentSrc || img.src || '').slice(-46),
            imgW: img.naturalWidth,
            moveRect: document.querySelector('#ciMove').getBoundingClientRect().toJSON(),
            stage: { x: stage.x, y: stage.y, w: stage.width, h: stage.height },
            vw: window.innerWidth, vh: window.innerHeight
          };
        }""")
        check('컷인: 포켓몬 이름 표시', len(dom['mon']) >= 2, dom['mon'])
        check('컷인: 특수 기술 이름 표시', len(dom['move']) >= 2 and ('메가' in dom['move'] or len(dom['move']) >= 4), dom['move'])
        check('컷인: 타입 표시', len(dom['type']) >= 1, dom['type'])
        check('컷인: 메가/전설 배지', len(dom['badge']) >= 2, dom['badge'])
        check('컷인: 포켓몬 일러스트 로드', dom['imgW'] > 100, f"{dom['imgSrc']} w={dom['imgW']}")
        check(f'{label}: 컷인이 화면 안에 들어옴', dom['stage']['x'] >= -1 and dom['stage']['x'] + dom['stage']['w'] <= dom['vw'] + 1,
              json.dumps(dom['stage']))
        check(f'{label}: 기술명이 화면 폭을 넘지 않음', dom['moveRect']['x'] >= -1 and dom['moveRect']['x'] + dom['moveRect']['width'] <= dom['vw'] + 1,
              json.dumps(dom['moveRect']))
        spoken = pg.evaluate("() => window.__spoken.map(s => s.text)")
        call = [s for s in spoken if s.endswith('!') and dom['move'] in s]
        check('컷인 음성: "포켓몬! 기술!" ko-KR 호출', bool(call), spoken[-3:])

        pg.screenshot(path=f'{OUT_DIR}/v8_cutin_{label}.png')

        # 컷인 종료 → 재개 + 특수 기술 피해
        t0 = time.time()
        resumed = False
        while time.time() - t0 < 8:
            pg.wait_for_timeout(100)
            stt = pg.evaluate("""() => {
              const i = window.PBS.battle().info();
              const log = [...document.querySelectorAll('#battleLog .log-line')].map(n => n.textContent).join('|');
              return { active: i.cutin.active, time: i.time, spHit: log.includes('강타했다') || log.includes('특수') };
            }""")
            if not stt['active']:
                resumed = True
                break
        check('컷인 종료 후 전투 재개', resumed, 'cutin hidden')
        time.sleep(0.9)
        after = pg.evaluate("""() => {
          const i = window.PBS.battle().info();
          const log = [...document.querySelectorAll('#battleLog .log-line')].map(n => n.textContent);
          return { time: i.time, specials: i.specialCount, hits: i.hits,
                   specialLine: log.some(t => t.includes('강타했다')), fx: i.fx, gpu: i.cutin };
        }""")
        check('특수 기술 데미지/로그 적용', after['hits'] > 0 and (after['specialLine'] or after['specials'] > 0), json.dumps(after, ensure_ascii=False))

        # 특수 기술 연출(ultra) 캡처 시도
        for _ in range(30):
            d = pg.evaluate("""() => {
              const b = window.PBS.battle(); const u = b.fxList.find(f => f.fx === 'ultra');
              return u ? { k: +(u.t / u.dur).toFixed(2), cut: b.info().cutin.active } : null;
            }""")
            if d and not d['cut'] and d['k'] > 0.2:
                pg.screenshot(path=f'{OUT_DIR}/v8_ultra_{label}.png')
                break
            pg.wait_for_timeout(80)

    # ---------- 6. 기술 애니메이션 레이어 + fps ----------
    def fps_with(on):
        pg.evaluate("(on) => { window.PBS.battle().animeOn = on; }", on)
        pg.wait_for_timeout(280)
        return pg.evaluate(FPS)

    on_runs, off_runs = [], []
    for _ in range(3):
        on_runs.append(fps_with(True))
        off_runs.append(fps_with(False))
    med = lambda a: sorted(a)[len(a) // 2]
    check(f'{label}: 애니메이션 레이어 ON fps ≥ OFF의 70%', med(on_runs) >= med(off_runs) * .7,
          f'on {on_runs} / off {off_runs}')
    check(f'{label}: fps 하한(헤드리스 소프트웨어 렌더) ≥ 8', med(on_runs) >= 8, med(on_runs))
    pg.evaluate("() => { window.PBS.battle().animeOn = true; }")

    # 텍스트에 NaN 없음
    nan_text = pg.evaluate("""() => window.PBS.battle().texts.filter(t => String(t.text).includes('NaN') || String(t.text).includes('undefined')).length""")
    check('화면 데미지 텍스트에 NaN 없음', nan_text == 0, nan_text)

    # ---------- 7. 모바일 레이아웃 ----------
    overflow = pg.evaluate("() => ({ doc: document.documentElement.scrollWidth, win: window.innerWidth })")
    check(f'{label}: 가로 스크롤 없음', overflow['doc'] <= overflow['win'] + 1, json.dumps(overflow))

    pg.wait_for_timeout(400)
    pg.screenshot(path=f'{OUT_DIR}/v8_arena_{label}.png')

    # ---------- 8. 결과 화면(기존 흐름 회귀) ----------
    if not pg.evaluate("() => document.querySelector('#resultOverlay').classList.contains('show')"):
        pg.locator('#battleSkip').click(force=True)
    pg.wait_for_timeout(1500)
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

with open(f'{OUT_DIR}/v8_e2e_result.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(json.dumps({k: {'pass': f"{v['passCount']}/{v['total']}", 'failed': v['failed'],
                      'errorCount': v['errorCount'], 'errors': v['errors']} for k, v in out.items()},
                 ensure_ascii=False, indent=2))
