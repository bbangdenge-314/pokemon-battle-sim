"""v5 라이브(GitHub Pages) 배포 확인 — HTTP 200 · v5 배지 · 한글 읽어주기 TTS 동작"""
import json, re, time, urllib.request
from playwright.sync_api import sync_playwright

URL = 'https://bbangdenge-314.github.io/pokemon-battle-sim/?v=20261209a'
RAW = 'https://bbangdenge-314.github.io/pokemon-battle-sim/index.html?v=20261209a'
STUB = r"""
(() => {
  const spoken = [];
  class U { constructor(t){ this.text=t; this.lang=''; this.rate=1; this.pitch=1; this.volume=1; this.voice=null; } }
  const s = { speaking:false, pending:false, paused:false,
    speak(u){ spoken.push({text:u.text, lang:u.lang, voice:u.voice?u.voice.name:null}); if(u.onstart) u.onstart(); },
    cancel(){}, pause(){}, resume(){},
    getVoices(){ return [{name:'Test Korean', lang:'ko-KR', localService:true, default:true}]; },
    addEventListener(){}, removeEventListener(){}, onvoiceschanged:null };
  try { Object.defineProperty(window,'speechSynthesis',{value:s,configurable:true}); } catch(e){ window.speechSynthesis=s; }
  try { Object.defineProperty(window,'SpeechSynthesisUtterance',{value:U,configurable:true}); } catch(e){ window.SpeechSynthesisUtterance=U; }
  window.__spoken = spoken;
})();
"""

out = {}
# 1) HTTP + 본문에 v5/TTS 반영 확인 (Pages 빌드 반영까지 잠시 대기)
html = ''
for i in range(20):
    with urllib.request.urlopen(RAW, timeout=20) as r:
        out['status'] = r.status
        html = r.read().decode('utf-8', 'replace')
    if 'id="ttsBtn"' in html and 'ver-badge">v5' in html:
        out['deployed_after_s'] = i * 10
        break
    time.sleep(10)
out['has_tts'] = 'id="ttsBtn"' in html
out['has_v5_badge'] = 'ver-badge">v5' in html
out['css_query'] = re.findall(r'css/style\.css\?v=(\w+)', html)[:1]
out['js_query'] = re.findall(r'js/main\.js\?v=(\w+)', html)[:1]

# 2) 실제 브라우저에서 TTS 동작
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    pg = ctx.new_page()
    pg.add_init_script(STUB)
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(1500)
    out['title'] = pg.title()
    out['tts_on'] = pg.evaluate("() => document.querySelector('#ttsBtn').classList.contains('on')")
    out['badge'] = pg.locator('.ver-badge').inner_text()
    pg.locator('#startBtn').click()
    pg.wait_for_timeout(700)
    out['tts_visible'] = pg.locator('#ttsBtn').is_visible()
    out['spoken_start'] = pg.evaluate("() => window.__spoken.map(s=>s.text)")
    pg.locator('.mode-card[data-mode="3"]').click()
    pg.wait_for_timeout(300)
    out['spoken_mode'] = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1].text : null")
    pg.locator('#navNext').click(); pg.wait_for_timeout(500)
    pg.locator('.stage-card[data-stage="snow"]').click(); pg.wait_for_timeout(300)
    out['spoken_stage'] = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1].text : null")
    pg.locator('#navNext').click(); pg.wait_for_timeout(500)
    pg.locator('#navNext').click(); pg.wait_for_timeout(500)
    pg.locator('#teamA .slot.empty').first.click(); pg.wait_for_timeout(600)
    pg.locator('#genChips .chip', has_text='3세대').first.click(); pg.wait_for_timeout(300)
    out['spoken_gen'] = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1].text : null")
    pg.locator('#typeChips .chip.type', has_text='물').first.click(); pg.wait_for_timeout(300)
    out['spoken_type'] = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1].text : null")
    pg.locator('#pickerGrid .pick-card').first.click(); pg.wait_for_timeout(400)
    out['spoken_mon'] = pg.evaluate("() => window.__spoken.length ? window.__spoken[window.__spoken.length-1].text : null")
    pg.screenshot(path='/workspace/downloads/pokemon-battle-sim/v5_live_picker.png')
    out['langs'] = pg.evaluate("() => [...new Set(window.__spoken.map(s=>s.lang))]")
    out['errors'] = errs[:5]
    out['errorCount'] = len(errs)
    ctx.close(); b.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
