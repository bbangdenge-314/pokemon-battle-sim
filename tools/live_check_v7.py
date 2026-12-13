"""v7 라이브(GitHub Pages) 배포 확인
- HTTP 200 · v7 배지 · ?v=20261213b 쿼리
- 등급 필터(전설 71·환상 23) · 전설/환상 배지 · TTS("전설, 뮤츠") · 아레나 오라/HUD · 콘솔 에러 0
"""
import json, re, time, urllib.request
from playwright.sync_api import sync_playwright

TAG = '20261213b'
URL = f'https://bbangdenge-314.github.io/pokemon-battle-sim/?v={TAG}'
RAW = f'https://bbangdenge-314.github.io/pokemon-battle-sim/index.html?v={TAG}'
OUT = '/workspace/downloads/pokemon-battle-sim'

STUB = r"""
(() => {
  const spoken = [];
  class FakeUtterance { constructor(text) { this.text = text; this.lang = ''; } }
  const synth = { speaking: false, pending: false, speak(u) { spoken.push({ text: u.text, lang: u.lang }); },
    cancel() {}, pause() {}, resume() {},
    getVoices() { return [{ name: 'Test Korean', lang: 'ko-KR', localService: true, default: true }]; },
    addEventListener() {}, removeEventListener() {}, onvoiceschanged: null };
  try { Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true }); } catch (e) { window.speechSynthesis = synth; }
  try { Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: FakeUtterance, configurable: true }); } catch (e) { window.SpeechSynthesisUtterance = FakeUtterance; }
  window.__spoken = spoken;
})();
"""

out = {}
html = ''
for i in range(24):
    with urllib.request.urlopen(RAW, timeout=20) as r:
        out['status'] = r.status
        html = r.read().decode('utf-8', 'replace')
    if 'ver-badge">v7' in html and TAG in html:
        out['deployed_after_s'] = i * 10
        break
    time.sleep(10)
out['has_v7_badge'] = 'ver-badge">v7' in html
out['css_query'] = re.findall(r'css/style\.css\?v=(\w+)', html)[:1]
out['js_query'] = re.findall(r'js/main\.js\?v=(\w+)', html)[:1]
out['rarity_chips'] = 'rarityChips' in html

with sync_playwright() as p:
    b = p.chromium.launch()
    for label, vp, mobile, touch in [
        ('desktop', {'width': 1440, 'height': 900}, False, False),
        ('mobile', {'width': 390, 'height': 844}, True, True),
    ]:
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=touch,
                            device_scale_factor=2 if mobile else 1)
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(STUB)
        pg.set_default_timeout(25000)
        pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(1600)
        r = {'title': pg.title(), 'badge': pg.locator('.ver-badge').inner_text().strip()}

        pg.locator('#startBtn').click()
        pg.wait_for_timeout(600)
        pg.evaluate("() => window.PBS.setMode(3)")
        pg.evaluate("() => window.PBS.go(3)")
        pg.wait_for_timeout(500)
        pg.locator('#teamA .slot.empty').first.click()
        pg.wait_for_timeout(150)
        r['autofocus_search'] = pg.evaluate("() => document.activeElement && document.activeElement.id === 'pickerSearch'")
        r['rarity_chips'] = pg.locator('#rarityChips .chip').count()
        r['leg_cards'] = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card.rarity-legendary').length")
        r['my_cards'] = pg.evaluate("() => document.querySelectorAll('#pickerGrid .pick-card.rarity-mythical').length")
        pg.locator('#rarityChips .chip.rarity-chip.mythical').click()
        pg.wait_for_timeout(400)
        r['my_filter_count'] = pg.locator('#pickerCount').inner_text().strip()
        if mobile:
            pg.screenshot(path=f'{OUT}/v7_live_picker_{label}.png')
        pg.locator('#rarityChips .chip', has_text='전체 등급').first.click()
        pg.locator('#pickerSearch').fill('150')
        pg.wait_for_timeout(400)
        r['search_150'] = pg.locator('#pickerGrid .pick-card .pc-name').first.inner_text().strip()
        pg.locator('#pickerGrid .pick-card').first.click()
        pg.wait_for_timeout(400)
        r['tts_last'] = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length - 1].text : null")
        r['slot_text'] = pg.locator('#teamA .slot').first.inner_text().replace('\n', ' ').strip()
        r['slot_class'] = pg.locator('#teamA .slot').first.get_attribute('class')
        pg.locator('#pickerClose').click()
        pg.wait_for_timeout(300)

        pg.evaluate("() => window.PBS.setTeams([150, 384, 151], [493, 25, 6])")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.PBS.go(4)")
        pg.wait_for_timeout(900)
        r['preview_badges'] = pg.evaluate("() => document.querySelectorAll('#previewTeams .rarity-badge').length")
        pg.locator('#startBattle').click()
        pg.wait_for_selector('#screenBattle.active', timeout=30000)
        pg.wait_for_timeout(3000)
        info = pg.evaluate("() => window.PBS.battle().info()")
        r['arena_rarity'] = {f['n']: f['r'] for f in info['rarity']}
        r['arena_badges'] = info['rarityHud']
        r['cast'] = pg.evaluate("() => [...document.querySelectorAll('#castLines .cast-line span')].map(e => e.textContent).slice(-3)")
        pg.screenshot(path=f'{OUT}/v7_live_arena_{label}.png')
        r['errors'] = errs[:5]
        r['errorCount'] = len(errs)
        out[label] = r
        ctx.close()
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
