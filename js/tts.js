/* ============================================================================
   한글 음성 읽어주기 (TTS)
   - 한글을 아직 모르는 아이가 무엇을 골랐는지 귀로 알 수 있게 선택 UI 라벨을 읽어 줌
   - speechSynthesis / SpeechSynthesisUtterance, lang = ko-KR (한국어 음성 우선 선택)
   - 새로 읽기 전에 cancel() → 연속 선택 시 이전 음성이 밀리지 않음
   - 켜기/끄기는 localStorage('pbs-tts')에 저장 (기본 ON)
   ========================================================================== */
const KEY = 'pbs-tts';
const synth = (typeof window !== 'undefined' && window.speechSynthesis) || null;
const supported = !!(synth && typeof window.SpeechSynthesisUtterance === 'function');

let enabled = true;
try { enabled = localStorage.getItem(KEY) !== 'off'; } catch (e) { /* storage 차단 환경 */ }

let koVoice = null;
let seq = 0;          // 연속 입력 시 마지막 요청만 읽도록 하는 토큰
let slowRetry = 0;

function normLang(l) { return String(l || '').replace('_', '-').toLowerCase(); }

/* 사용 가능한 한국어 음성 선택: ko-KR 로컬 → ko-KR → ko* */
function pickVoice() {
  if (!supported) return null;
  let voices = [];
  try { voices = synth.getVoices() || []; } catch (e) { voices = []; }
  if (!voices.length) return koVoice;
  const ko = voices.filter((v) => normLang(v.lang).startsWith('ko'));
  if (!ko.length) { koVoice = null; return null; }
  const kr = ko.filter((v) => normLang(v.lang) === 'ko-kr');
  koVoice =
    kr.find((v) => v.localService && /yuna|sora|google|korean|한국/i.test(v.name || '')) ||
    kr.find((v) => v.localService) ||
    kr[0] ||
    ko[0];
  return koVoice;
}

export function isTTSSupported() { return supported; }
export function isTTSEnabled() { return enabled && supported; }

export function cancelTTS() {
  if (!supported) return;
  try { synth.cancel(); } catch (e) { /* ignore */ }
}

/**
 * 한글 문장을 읽어 준다.
 * @param {string} text
 * @param {{rate?:number, pitch?:number, volume?:number, force?:boolean}} opts
 *        force: 토글이 꺼져 있어도 읽기(토글 안내음 등)
 */
export function speak(text, opts = {}) {
  if (!supported) return false;
  if (!enabled && !opts.force) return false;
  const msg = String(text == null ? '' : text).trim();
  if (!msg) return false;

  const rate = opts.rate == null ? 1 : opts.rate;
  const pitch = opts.pitch == null ? 1.05 : opts.pitch;
  const volume = opts.volume == null ? 1 : opts.volume;

  const my = ++seq;
  let busy = false;
  try { busy = !!(synth.speaking || synth.pending); } catch (e) { busy = false; }
  // 이전 음성을 먼저 끊어 새 선택이 밀리지 않게 한다.
  try { synth.cancel(); } catch (e) { /* ignore */ }

  const fire = () => {
    if (my !== seq) return;              // 더 새로운 요청이 있으면 건너뜀
    if (!supported) return;
    try {
      const u = new window.SpeechSynthesisUtterance(msg);
      u.lang = 'ko-KR';
      const v = pickVoice();
      if (v) u.voice = v;
      u.rate = rate;
      u.pitch = pitch;
      u.volume = volume;
      synth.speak(u);
    } catch (e) { /* ignore */ }
  };

  if (busy) {
    // Chrome 계열: cancel 직후 같은 태스크에서 speak하면 무시되는 경우가 있어 아주 짧게 미룬다.
    clearTimeout(slowRetry);
    slowRetry = setTimeout(fire, 70);
  } else {
    fire();
  }
  return true;
}

/* 토글 상태를 버튼 UI에 반영 */
function syncButton(btn) {
  if (!btn) return;
  btn.classList.toggle('on', enabled && supported);
  btn.setAttribute('aria-pressed', enabled && supported ? 'true' : 'false');
  const ico = btn.querySelector('.tts-ico');
  const txt = btn.querySelector('.tts-txt');
  if (ico) ico.textContent = enabled && supported ? '🔈' : '🔕';
  if (txt) txt.textContent = !supported ? '읽기 불가' : enabled ? '한글 읽기' : '읽기 끔';
  btn.title = !supported
    ? '이 브라우저는 음성 읽기를 지원하지 않아요'
    : enabled ? '한글 읽어주기 끄기' : '한글 읽어주기 켜기';
}

export function setTTSEnabled(v, { announce = false } = {}) {
  const next = !!v && supported;
  const prev = enabled;
  enabled = next;
  try { localStorage.setItem(KEY, next ? 'on' : 'off'); } catch (e) { /* ignore */ }
  if (!next) cancelTTS();
  syncButton(document.getElementById('ttsBtn'));
  if (announce && prev !== next) {
    speak(next ? '읽어주기를 켰어요' : '읽어주기를 껐어요', { force: true });
  }
  return enabled;
}

export function initTTS() {
  const btn = document.getElementById('ttsBtn');
  syncButton(btn);
  if (!supported) {
    if (btn) { btn.disabled = true; btn.classList.add('unsupported'); }
    return;
  }
  pickVoice();
  try {
    if (synth.addEventListener) synth.addEventListener('voiceschanged', pickVoice);
    synth.onvoiceschanged = pickVoice;   // 구형 브라우저 폴백
  } catch (e) { /* ignore */ }

  if (btn) {
    btn.addEventListener('click', () => {
      setTTSEnabled(!enabled, { announce: true });
    });
  }
}

/* data-tts 속성이 붙은 버튼을 누르면 그 라벨을 읽어 주는 공통 처리 */
export function initTTSDelegation() {
  document.addEventListener('click', (e) => {
    const el = e.target && e.target.closest ? e.target.closest('[data-tts]') : null;
    if (!el) return;
    const text = el.getAttribute('data-tts');
    if (text) speak(text);
  });
}
