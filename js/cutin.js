/* ============================================================================
   특수 기술 컷인 연출 (v8)
   - 전투를 잠시 멈추고 어두운 화면 + 타입 컬러 광선 위에
     포켓몬 대형 일러스트 · 이름 · 특수 기술 이름을 애니메이션으로 띄운다
   - Web Speech API(ko-KR)로 "뮤츠! 메가 사이코브레이크!" 를 또렷하게 호출
   - 배속에 따라 길이를 줄이고, 동시 발동은 battle-ui 가 큐로 순차 처리
   ========================================================================== */
import { getArt, playCry, sfx, isSoundOn } from './sprites.js';
import { speak, cancelTTS } from './tts.js';

export class Cutin {
  constructor(el) {
    this.el = el || document.getElementById('cutin');
    this.active = false;
    this.t = 0;
    this.dur = 2.05;
    this.ev = null;
    this.el && (this.el.cutin = this);
  }

  /* 배속별 컷인 길이(초) — 2x/3x 에서도 답답하지 않게 */
  durFor(speed) {
    if (speed >= 2) return 1.2;
    if (speed >= 1.5) return 1.5;
    return 1.95;
  }

  show(ev, speed = 1) {
    if (!this.el) return;
    this.ev = ev;
    this.active = true;
    this.t = 0;
    this.dur = this.durFor(speed);
    const e = this.el;
    e.style.setProperty('--ci-dur', this.dur + 's');
    e.style.setProperty('--ci-col', ev.color || '#7fc4ff');
    e.style.setProperty('--ci-sec', ev.second || '#ffffff');
    e.dataset.type = ev.type || '';
    e.dataset.mega = ev.mega ? '1' : '0';
    e.dataset.side = ev.side || 'A';
    e.classList.remove('show');
    // 애니메이션 재시작
    void e.offsetWidth;
    const monEl = e.querySelector('#ciMon');
    const moveEl = e.querySelector('#ciMove');
    const typeEl = e.querySelector('#ciType');
    const badgeEl = e.querySelector('#ciBadge');
    const imgEl = e.querySelector('#ciImg');
    const subEl = e.querySelector('#ciSub');
    if (monEl) monEl.textContent = ev.mega ? (ev.megaName || ev.name) : ev.name;
    if (moveEl) moveEl.textContent = ev.specialName;    if (typeEl) { typeEl.textContent = ev.type || ''; typeEl.style.background = ev.color || '#7fc4ff'; }
    if (badgeEl) {
      badgeEl.textContent = ev.mega ? 'MEGA' : ev.rarity === 'legendary' ? '전설' : ev.rarity === 'mythical' ? '환상' : '특수 기술';
      badgeEl.className = 'ci-badge' + (ev.mega ? ' mega' : ev.rarity === 'legendary' ? ' legendary' : ev.rarity === 'mythical' ? ' mythical' : '');
    }
    if (subEl) subEl.textContent = ev.mega ? '메가진화 컨셉 · 초필살기' : '시그니처 초필살기';
    if (imgEl) {
      imgEl.removeAttribute('src');
      getArt(ev.id).then((a) => { if (a && a.src && this.ev === ev) imgEl.src = a.src; });
    }
    e.classList.add('show');
    e.setAttribute('aria-hidden', 'false');
    this._fit(moveEl);
    this._fit(monEl);

    /* 음성: 기존 읽기/효과음과 겹치지 않게 먼저 정리하고 한 번에 호출 */
    try { cancelTTS(); } catch (err) { /* ignore */ }
    if (isSoundOn()) { try { sfx('riser', 1); } catch (err) { /* ignore */ } }
    speak(`${ev.name}! ${ev.specialName}!`, { rate: 1.04, pitch: .92, volume: 1 });
  }

  /* 긴 기술명이 화면을 넘지 않도록 폰트 크기를 줄여 맞춘다 */
  _fit(el) {
    if (!el) return;
    el.style.fontSize = '';
    const maxW = Math.min(window.innerWidth * .94, 720);
    let size = parseFloat(getComputedStyle(el).fontSize) || 32;
    let guard = 0;
    while (el.scrollWidth > maxW && size > 16 && guard++ < 24) {
      size -= Math.max(1, size * .06);
      el.style.fontSize = size.toFixed(1) + 'px';
    }
  }

  /* 실시간(초) 진행 — true 를 돌려주면 종료 */
  tick(dt) {
    if (!this.active) return true;
    this.t += dt;
    if (this.t >= this.dur) {
      this.hide();
      return true;
    }
    return false;
  }

  hide() {
    this.active = false;
    this.t = 0;
    if (!this.el) return;
    this.el.classList.remove('show');
    this.el.setAttribute('aria-hidden', 'true');
    // 컷인 종료 직후 포켓몬 울음소리 (음성과 겹치지 않도록 이 시점에)
    if (this.ev && isSoundOn()) { try { playCry(this.ev.id, .3); } catch (e) { /* ignore */ } }
    this.ev = null;
  }
}
