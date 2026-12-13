"""v6 라이브(GitHub Pages) 배포 확인 — v6 배지 · 선택 모달 자동 포커스 없음 · 검색 동작 · 콘솔 에러"""
import json, re, time, urllib.request
from playwright.sync_api import sync_playwright

TAG = '20261213a'
URL = f'https://bbangdenge-314.github.io/pokemon-battle-sim/?v={TAG}'
RAW = f'https://bbangdenge-314.github.io/pokemon-battle-sim/index.html?v={TAG}'


def active(pg):
    return pg.evaluate("() => { const a = document.activeElement; return { id: a ? (a.id || '') : null, tag: a ? a.tagName : null, isSearch: !!(a && a.id === 'pickerSearch') }; }")


out = {}
html = ''
for i in range(24):
    with urllib.request.urlopen(RAW, timeout=20) as r:
        out['status'] = r.status
        html = r.read().decode('utf-8', 'replace')
    if 'ver-badge">v6' in html and TAG in html:
        out['deployed_after_s'] = i * 10
        break
    time.sleep(10)
out['has_v6_badge'] = 'ver-badge">v6' in html
out['css_query'] = re.findall(r'css/style\.css\?v=(\w+)', html)[:1]
out['js_query'] = re.findall(r'js/main\.js\?v=(\w+)', html)[:1]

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
        pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(1500)
        r = {'title': pg.title()}
        r['badge'] = pg.locator('.ver-badge').inner_text().strip()
        pg.locator('#startBtn').click()
        pg.wait_for_timeout(600)
        pg.evaluate("() => window.PBS.setMode(3)")
        pg.evaluate("() => window.PBS.go(3)")
        pg.wait_for_timeout(500)
        pg.locator('#teamA .slot.empty').first.click()
        pg.wait_for_timeout(120)
        r['active_early'] = active(pg)
        pg.wait_for_timeout(400)
        r['active_after'] = active(pg)
        r['modal_shown'] = pg.locator('#picker').evaluate("el => el.classList.contains('show')")
        pg.screenshot(path=f'/workspace/downloads/pokemon-battle-sim/v6_live_picker_{label}.png')
        # 직접 탭 → 검색
        pg.locator('#pickerSearch').click()
        pg.wait_for_timeout(150)
        r['search_focused_on_tap'] = active(pg)['isSearch']
        pg.locator('#pickerSearch').fill('피카츄')
        pg.wait_for_timeout(400)
        r['search_count'] = pg.locator('#pickerCount').inner_text().strip()
        r['search_first'] = pg.locator('#pickerGrid .pick-card .pc-name').first.inner_text().strip()
        pg.locator('#pickerSearch').fill('')
        pg.wait_for_timeout(300)
        # 카드 선택 → 슬롯 배치 확인
        pg.locator('#pickerGrid .pick-card').first.click()
        pg.wait_for_timeout(400)
        r['slot_text'] = pg.locator('#teamA .slot').first.inner_text().replace('\n', ' ').strip()
        r['errors'] = errs[:5]
        r['errorCount'] = len(errs)
        out[label] = r
        ctx.close()
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
