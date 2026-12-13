/* ============================================================================
   애니메이션급 기술 연출 (v8)
   - drawAnimeLayer : 일반 기술 위에 타입별로 한 겹 더 얹는 역동적인 연출
       (불티 소용돌이 · 물보라 크레스트 · 감전 아크 · 잎날 회오리 · 염동력 왜곡 …
        18타입 각각 다른 질감)
   - drawUltra      : 특수 기술(시그니처/메가) 컷인 직후의 초필살기 연출
       (화염 소용돌이 · 다단 낙뢰 · 대파도 · 솔라 레이저 · 염동 폭발 · 심연 개방 …
        타입별 아키타입 8종 + 범용 폭발)
   - 파티클/그라디언트 개수를 묶어 모바일 60fps 예산 안에서 동작
   ========================================================================== */

const TAU = Math.PI * 2;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const rnd = (a = 1, b = 0) => b + Math.random() * (a - b);

function hexA(hex, a) {
  if (!hex || hex[0] !== '#') return `rgba(255,255,255,${a})`;
  const h = hex.slice(1);
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}

function dot(ctx, x, y, r, col, a) {
  ctx.fillStyle = hexA(col, a);
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
}

function ring(ctx, x, y, rx, ry, col, a, lw = 2) {
  ctx.strokeStyle = hexA(col, a);
  ctx.lineWidth = lw;
  ctx.beginPath(); ctx.ellipse(x, y, Math.max(.5, rx), Math.max(.5, ry), 0, 0, TAU); ctx.stroke();
}

function glow(ctx, x, y, r, col, a) {
  const g = ctx.createRadialGradient(x, y, 0, x, y, Math.max(1, r));
  g.addColorStop(0, hexA('#ffffff', a));
  g.addColorStop(.32, hexA(col, a * .8));
  g.addColorStop(1, hexA(col, 0));
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
}

/* 회전하는 집중선(스피드 라인) ----------------------------------------- */
function speedLines(ctx, x, y, r, n, t, col, a, w = 2) {
  ctx.strokeStyle = hexA(col, a);
  ctx.lineWidth = w;
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * TAU + t * .35 + (i % 2) * .06;
    const r0 = r * (i % 3 === 0 ? .55 : .78);
    ctx.moveTo(x + Math.cos(ang) * r0, y + Math.sin(ang) * r0 * .72);
    ctx.lineTo(x + Math.cos(ang) * r, y + Math.sin(ang) * r * .72);
  }
  ctx.stroke();
}

/* ============================================================================
   일반 기술 — 타입별 추가 레이어
   ========================================================================== */
export function drawAnimeLayer(ctx, fx, k, cam) {
  if (!fx || fx.fx === 'ultra' || fx.fx === 'zonehit' || fx.fx === 'ring' || fx.fx === 'buff' || fx.fx === 'shield') return;
  const type = fx.type;
  if (!type) return;
  const col = fx.color || '#ffffff';
  const sec = fx.second || '#ffffff';
  const u = cam.unit;
  const t = cam.t || 0;
  const a = cam.project(fx.x, fx.y, cam.W, cam.H);
  const b = fx.tx !== undefined ? cam.project(fx.tx, fx.ty, cam.W, cam.H) : a;
  const ax = a.x, ay = a.y - u * .34 * a.s;
  const bx = b.x, by = b.y - u * .3 * b.s;
  const born = clamp(k / .18, 0, 1);
  const fade = k > .62 ? (1 - k) / .38 : 1;
  const A = born * fade;
  if (A <= .01) return;
  const big = !!fx.big;

  ctx.save();
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  /* 모든 타입 공통: 착탄 충격 링 + 빛무리 */
  if (k > .1) {
    ctx.globalCompositeOperation = 'lighter';
    const rr = u * (.10 + k * (big ? .52 : .34));
    ring(ctx, bx, by, rr, rr * .46, col, (1 - k) * (big ? .55 : .35) * A, 2.4 * (1 - k) + .6);
    ring(ctx, bx, by, rr * .72, rr * .33, sec, (1 - k) * .28 * A, 1.4 * (1 - k) + .4);
    if (big || fx.big) glow(ctx, bx, by, u * (.16 + k * .4), col, (1 - k) * .16);
    ctx.globalCompositeOperation = 'source-over';
  }

  switch (type) {
    /* --- 불꽃: 열기 아지랑이 + 불티 소용돌이 ------------------------------ */
    case '불꽃': {
      ctx.globalCompositeOperation = 'lighter';
      // 열기 아지랑이 (위로 흔들리는 호)
      for (let i = 0; i < 3; i++) {
        const yy = by - u * (.1 + i * .12) - k * u * .2;
        ctx.strokeStyle = hexA(sec, .16 * A * (1 - i * .25));
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        for (let x = -u * .3; x <= u * .3; x += u * .06) {
          const y = yy + Math.sin(x / (u * .09) + t * 6 + i) * u * .022;
          x === -u * .3 ? ctx.moveTo(bx + x, y) : ctx.lineTo(bx + x, y);
        }
        ctx.stroke();
      }
      // 불티 소용돌이
      for (let i = 0; i < 14; i++) {
        const p = (i / 14 + t * .08) % 1;
        const ang = i * 1.7 + t * 2.6;
        const rr = u * (.06 + p * .34) * (1 + k * .3);
        const px = bx + Math.cos(ang) * rr;
        const py = by - u * .05 - p * u * .42 + Math.sin(ang) * rr * .35;
        dot(ctx, px, py, u * .012 * (1.4 - p) * (big ? 1.4 : 1), i % 3 ? col : sec, .55 * (1 - p) * A);
      }
      break;
    }
    /* --- 물: 물보라 크레스트 + 압력 물방울 ------------------------------- */
    case '물': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 3; i++) {
        const rr = u * (.14 + k * .42 + i * .07);
        ctx.strokeStyle = hexA(sec, (1 - k) * .5 * A);
        ctx.lineWidth = u * .014 * (1 - k) + .8;
        ctx.beginPath(); ctx.ellipse(bx, by, rr, rr * .4, 0, Math.PI * 1.02, Math.PI * 1.98); ctx.stroke();
        ctx.strokeStyle = hexA(col, (1 - k) * .35 * A);
        ctx.beginPath(); ctx.ellipse(bx, by, rr * .8, rr * .3, 0, Math.PI * 1.05, Math.PI * 1.95); ctx.stroke();
      }
      for (let i = 0; i < 12; i++) {
        const ang = -Math.PI * .12 - (i / 12) * Math.PI * .76;
        const rr = u * (.14 + (i % 5) * .05) * (1 + k * .8);
        dot(ctx, bx + Math.cos(ang) * rr, by + Math.sin(ang) * rr * .6, u * .011 * (1.5 - k), i % 2 ? sec : col, .5 * (1 - k * .6) * A);
      }
      break;
    }
    /* --- 전기: 몸을 감는 감전 아크 + 지면 스파크 -------------------------- */
    case '전기': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 2; i++) {
        ctx.strokeStyle = hexA(col, .7 * A);
        ctx.shadowColor = col; ctx.shadowBlur = 12;
        ctx.lineWidth = 1.8;
        ctx.beginPath();
        const rr = u * (.14 + k * .12) * (1 + i * .3);
        for (let s = 0; s <= 10; s++) {
          const ang = (s / 10) * TAU + t * 1.4 + i;
          const jr = rr * (1 + (s % 2 ? .18 : -.12));
          const px = bx + Math.cos(ang) * jr;
          const py = by - u * .2 + Math.sin(ang) * jr * .8;
          s ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
        }
        ctx.stroke();
        ctx.shadowBlur = 0;
      }
      // 지면에 흐르는 잔류 전류
      for (let i = 0; i < 5; i++) {
        const ang = rnd(TAU);
        ctx.strokeStyle = hexA(sec, .55 * (1 - k) * A);
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        let px = bx, py = by;
        ctx.moveTo(px, py);
        for (let s = 1; s <= 3; s++) {
          px += Math.cos(ang) * u * .05 * s + rnd(u * .02, -u * .02);
          py += Math.sin(ang) * u * .02 * s;
          ctx.lineTo(px, py);
        }
        ctx.stroke();
      }
      break;
    }
    /* --- 풀: 회전 잎날 + 초록 포자 --------------------------------------- */
    case '풀': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 7; i++) {
        const ang = i * .9 + t * 3.2;
        const rr = u * (.10 + k * .22) * (1 + (i % 3) * .25);
        const px = bx + Math.cos(ang) * rr;
        const py = by - u * .12 + Math.sin(ang) * rr * .5;
        ctx.save();
        ctx.translate(px, py); ctx.rotate(ang + t * 2);
        ctx.fillStyle = hexA(i % 2 ? sec : col, .5 * A);
        ctx.beginPath();
        ctx.moveTo(u * .035, 0);
        ctx.quadraticCurveTo(0, -u * .02, -u * .035, 0);
        ctx.quadraticCurveTo(0, u * .02, u * .035, 0);
        ctx.fill();
        ctx.restore();
      }
      for (let i = 0; i < 8; i++) {
        const ang = i * 2.3 + t;
        dot(ctx, bx + Math.cos(ang) * u * .2 * (1 + k), by - u * .1 + Math.sin(ang) * u * .12, u * .008, sec, .4 * A);
      }
      break;
    }
    /* --- 에스퍼: 공간 왜곡 링 + 부유 파편 -------------------------------- */
    case '에스퍼': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 3; i++) {
        const rr = u * (.12 + k * .3 + i * .05);
        ctx.strokeStyle = hexA(i === 0 ? sec : col, (1 - k) * .45 * A);
        ctx.lineWidth = 2 + (2 - i);
        ctx.beginPath();
        ctx.ellipse(bx, by - u * .16, rr, rr * .62, t * .8 + i * .7, 0, TAU);
        ctx.stroke();
      }
      for (let i = 0; i < 5; i++) {
        const ang = i * 1.26 + t * 1.1;
        const rr = u * (.18 + k * .16);
        const px = bx + Math.cos(ang) * rr, py = by - u * .16 + Math.sin(ang) * rr * .55;
        ctx.save(); ctx.translate(px, py); ctx.rotate(ang);
        ctx.fillStyle = hexA(col, .35 * A);
        ctx.beginPath();
        ctx.moveTo(0, -u * .014); ctx.lineTo(u * .02, 0); ctx.lineTo(0, u * .014); ctx.lineTo(-u * .02, 0);
        ctx.closePath(); ctx.fill();
        ctx.restore();
      }
      break;
    }
    /* --- 고스트: 그림자 촉수 + 검은 안개 --------------------------------- */
    case '고스트': {
      ctx.globalCompositeOperation = 'source-over';
      for (let i = 0; i < 3; i++) {
        const x0 = bx + (i - 1) * u * .1;
        ctx.strokeStyle = hexA(i === 1 ? '#0a0614' : col, .5 * A);
        ctx.lineWidth = u * .016 * (1 - k * .4) + 1;
        ctx.beginPath();
        ctx.moveTo(x0, by);
        ctx.bezierCurveTo(
          x0 + Math.sin(t * 3 + i) * u * .09, by - u * (.12 + k * .16),
          x0 - Math.cos(t * 2.2 + i) * u * .07, by - u * (.22 + k * .2),
          x0 + Math.sin(t * 1.6 + i) * u * .05, by - u * (.34 + k * .2)
        );
        ctx.stroke();
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 7; i++) {
        const p = (i / 7 + t * .2) % 1;
        dot(ctx, bx + Math.sin(i * 2.7 + t) * u * .16, by - p * u * .34, u * .012 * (1 - p), col, .5 * (1 - p) * A);
      }
      break;
    }
    /* --- 드래곤: 용의 궤적 + 금빛 충격 ----------------------------------- */
    case '드래곤': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 2; i++) {
        ctx.strokeStyle = hexA(i ? col : sec, .45 * A);
        ctx.lineWidth = u * (.012 + i * .006) * (1.6 - k);
        ctx.beginPath();
        for (let s = 0; s <= 14; s++) {
          const p = s / 14;
          const px = bx + Math.cos(p * TAU * .8 + t * 1.6 + i * Math.PI) * u * (.16 + p * .06);
          const py = by - u * .16 + Math.sin(p * TAU * .8 + t * 1.6 + i * Math.PI) * u * .12;
          s ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
        }
        ctx.stroke();
      }
      ring(ctx, bx, by, u * (.12 + k * .4), u * (.06 + k * .2), '#ffe08a', .35 * (1 - k) * A, 2);
      break;
    }
    /* --- 얼음: 솟아오르는 결정 + 서리 ------------------------------------ */
    case '얼음': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 5; i++) {
        const ang = i * 1.26 + .3;
        const rr = u * (.08 + k * .18);
        const px = bx + Math.cos(ang) * rr, py = by + Math.sin(ang) * rr * .5;
        const hh = u * (.05 + (i % 3) * .025) * (1 + k);
        ctx.strokeStyle = hexA(sec, .6 * A);
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px + Math.cos(ang) * hh * .5, py - hh);
        ctx.lineTo(px + Math.cos(ang) * hh, py);
        ctx.stroke();
      }
      ring(ctx, bx, by, u * (.1 + k * .3), u * (.05 + k * .14), '#dffaff', .45 * (1 - k) * A, 1.6);
      break;
    }
    /* --- 페어리: 반짝임 + 마법진 ----------------------------------------- */
    case '페어리': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 8; i++) {
        const ang = i * .79 + t * 1.3;
        const rr = u * (.10 + k * .3) * (1 + (i % 3) * .3);
        const px = bx + Math.cos(ang) * rr, py = by - u * .14 + Math.sin(ang) * rr * .6;
        const sz = u * .012 * (1.6 - k) * (i % 2 ? 1.5 : 1);
        ctx.fillStyle = hexA(i % 2 ? '#ffffff' : col, .75 * A);
        ctx.beginPath();
        for (let s = 0; s < 5; s++) {
          const aa = (s / 5) * TAU - Math.PI / 2;
          const rr2 = s % 1 === 0 ? sz : sz * .45;
          s ? ctx.lineTo(px + Math.cos(aa) * rr2, py + Math.sin(aa) * rr2) : ctx.moveTo(px + Math.cos(aa) * rr2, py + Math.sin(aa) * rr2);
          const ab = aa + TAU / 10;
          ctx.lineTo(px + Math.cos(ab) * sz * .42, py + Math.sin(ab) * sz * .42);
        }
        ctx.closePath(); ctx.fill();
      }
      ring(ctx, bx, by, u * (.12 + k * .28), u * (.06 + k * .14), sec, .35 * (1 - k) * A, 1.4);
      break;
    }
    /* --- 악: 초승달 참격 ------------------------------------------------- */
    case '악': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 2; i++) {
        ctx.strokeStyle = hexA(i ? col : '#1a0f2a', .6 * A);
        ctx.lineWidth = u * (.02 - i * .006) * (1.4 - k);
        ctx.beginPath();
        const r0 = u * (.18 + k * .2);
        ctx.arc(bx, by - u * .15, r0, -.6 + t * 2 + i, 1.5 + t * 2 + i);
        ctx.stroke();
      }
      break;
    }
    /* --- 강철: 칼날 번뜩임 ----------------------------------------------- */
    case '강철': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 4; i++) {
        const ang = i * 1.57 + .4;
        const rr = u * (.1 + k * .22);
        const px = bx + Math.cos(ang) * rr, py = by - u * .14 + Math.sin(ang) * rr * .5;
        const len = u * .09 * (1 - k * .3);
        ctx.strokeStyle = hexA('#ffffff', .8 * A * (1 - k * .5));
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.moveTo(px - Math.cos(ang) * len, py - Math.sin(ang) * len); ctx.lineTo(px + Math.cos(ang) * len, py + Math.sin(ang) * len); ctx.stroke();
      }
      ring(ctx, bx, by, u * (.1 + k * .26), u * (.05 + k * .12), '#cfd8e8', .3 * (1 - k) * A, 1.6);
      break;
    }
    /* --- 격투: 충격 별 + 속도선 ------------------------------------------- */
    case '격투': {
      ctx.globalCompositeOperation = 'lighter';
      const spikes = 8;
      const R = u * (.13 + k * .26);
      ctx.strokeStyle = hexA(sec, .55 * (1 - k) * A);
      ctx.lineWidth = 2.4 * (1 - k) + .8;
      ctx.beginPath();
      for (let i = 0; i < spikes; i++) {
        const ang = (i / spikes) * TAU + t * .4;
        const r1 = R * (i % 2 ? .55 : 1);
        ctx.moveTo(bx + Math.cos(ang) * R * .18, by - u * .16 + Math.sin(ang) * R * .18);
        ctx.lineTo(bx + Math.cos(ang) * r1, by - u * .16 + Math.sin(ang) * r1);
      }
      ctx.stroke();
      speedLines(ctx, bx, by - u * .16, R * 1.5, 10, t, col, .25 * (1 - k) * A, 1.6);
      break;
    }
    /* --- 땅/바위: 갈라진 지면 + 돌조각 ------------------------------------ */
    case '땅': case '바위': {
      ctx.globalCompositeOperation = 'source-over';
      ctx.strokeStyle = hexA('#3a2a18', .55 * A);
      ctx.lineWidth = 2 * (1 - k) + .6;
      for (let i = 0; i < 5; i++) {
        const ang = i * 1.26 + .2;
        ctx.beginPath(); ctx.moveTo(bx, by);
        let px = bx, py = by;
        for (let s = 1; s <= 3; s++) {
          px += Math.cos(ang) * u * .07 * (1 + k) + rnd(u * .02, -u * .02);
          py += Math.sin(ang) * u * .03 * (1 + k);
          ctx.lineTo(px, py);
        }
        ctx.stroke();
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 6; i++) {
        const ang = i * 1.05;
        const rr = u * (.1 + k * .24);
        const px = bx + Math.cos(ang) * rr, py = by - Math.abs(Math.sin(ang)) * rr * .5;
        ctx.fillStyle = hexA(i % 2 ? col : '#6b5230', .5 * A);
        ctx.save(); ctx.translate(px, py); ctx.rotate(ang + t);
        ctx.beginPath(); ctx.moveTo(0, -u * .016); ctx.lineTo(u * .016, 0); ctx.lineTo(0, u * .016); ctx.lineTo(-u * .016, 0); ctx.closePath(); ctx.fill();
        ctx.restore();
      }
      break;
    }
    /* --- 독: 기포 + 독무 ------------------------------------------------ */
    case '독': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 9; i++) {
        const p = (i / 9 + t * .3) % 1;
        const px = bx + Math.sin(i * 1.9 + t) * u * .14;
        const py = by - p * u * .4;
        ctx.strokeStyle = hexA(col, .45 * (1 - p) * A);
        ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(px, py, u * .012 * (1.6 - p), 0, TAU); ctx.stroke();
      }
      ring(ctx, bx, by, u * (.1 + k * .28), u * (.05 + k * .13), col, .3 * (1 - k) * A, 1.6);
      break;
    }
    /* --- 벌레: 군무 + 그물 ---------------------------------------------- */
    case '벌레': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 10; i++) {
        const ang = i * .63 + t * 2.4;
        const rr = u * (.08 + (i % 4) * .05) * (1 + k * .5);
        dot(ctx, bx + Math.cos(ang) * rr, by - u * .16 + Math.sin(ang) * rr * .6, u * .009, i % 2 ? sec : col, .55 * A);
      }
      ctx.strokeStyle = hexA(sec, .2 * (1 - k) * A);
      ctx.lineWidth = 1;
      for (let i = 0; i < 4; i++) {
        const aa = (i / 4) * Math.PI;
        ctx.beginPath();
        ctx.moveTo(bx - Math.cos(aa) * u * .28, by - u * .16 - Math.sin(aa) * u * .18);
        ctx.lineTo(bx + Math.cos(aa) * u * .28, by - u * .16 + Math.sin(aa) * u * .18);
        ctx.stroke();
      }
      break;
    }
    /* --- 비행: 돌풍 초승달 + 깃털 --------------------------------------- */
    case '비행': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 3; i++) {
        ctx.strokeStyle = hexA(i === 1 ? sec : col, .4 * (1 - k) * A);
        ctx.lineWidth = 2.2 * (1 - k) + .6;
        ctx.beginPath();
        ctx.arc(bx, by - u * .18, u * (.14 + k * .24 + i * .05), -1.1 + t, .5 + t);
        ctx.stroke();
      }
      for (let i = 0; i < 4; i++) {
        const px = bx + Math.sin(i * 2 + t) * u * .18;
        const py = by - u * .1 - (i % 3) * u * .08;
        ctx.strokeStyle = hexA(sec, .35 * A);
        ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(px, py); ctx.quadraticCurveTo(px + u * .03, py - u * .02, px + u * .06, py); ctx.stroke();
      }
      break;
    }
    /* --- 노말: 충격파 + 별 ---------------------------------------------- */
    default: {
      ctx.globalCompositeOperation = 'lighter';
      ring(ctx, bx, by, u * (.12 + k * .34), u * (.06 + k * .18), col, .35 * (1 - k) * A, 2);
      speedLines(ctx, bx, by - u * .16, u * (.2 + k * .3), 8, t, sec, .2 * (1 - k) * A, 1.4);
      break;
    }
  }
  ctx.restore();
}

/* ============================================================================
   특수 기술 — 초필살기 연출
   ========================================================================== */
export function drawUltra(ctx, fx, k, cam) {
  const u = cam.unit, W = cam.W, H = cam.H;
  const t = cam.t || 0;
  const a = cam.project(fx.x, fx.y, W, H);
  const b = fx.tx !== undefined ? cam.project(fx.tx, fx.ty, W, H) : a;
  const bx = b.x, by = b.y - u * .16;
  const col = fx.color || '#ffffff';
  const sec = fx.second || '#ffffff';
  const kind = fx.kind || 'burst';
  const big = !!fx.big;
  const charge = clamp(k / .24, 0, 1);
  const blast = clamp((k - .14) / .22, 0, 1);
  const fade = k > .7 ? (1 - k) / .3 : 1;
  const A = fade;

  ctx.save();
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  /* 배경: 타입 컬러 광원 + 집중선 --------------------------------------- */
  ctx.globalCompositeOperation = 'lighter';
  const bg = ctx.createRadialGradient(bx, by, 0, bx, by, Math.max(W, H) * .8);
  bg.addColorStop(0, hexA(col, .34 * (charge * .4 + blast * .5) * A));
  bg.addColorStop(.4, hexA(col, .13 * A));
  bg.addColorStop(1, hexA(col, 0));
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  speedLines(ctx, bx, by, Math.max(W, H) * .62, 26, t, col, .22 * blast * A, 2.2);
  ctx.globalCompositeOperation = 'source-over';

  /* 사전 충전: 모여드는 빛의 구 -------------------------------------- */
  if (k < .3) {
    ctx.globalCompositeOperation = 'lighter';
    const cr = u * (.3 - k * .5);
    glow(ctx, bx, by - u * .1, Math.max(u * .04, cr), col, .8 * (1 - k / .3));
    for (let i = 0; i < 10; i++) {
      const ang = i * .63 + t * 3;
      const rr = u * (.24 - k * .7);
      dot(ctx, bx + Math.cos(ang) * rr, by - u * .1 + Math.sin(ang) * rr * .7, u * .01, sec, .6);
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  /* 지면 충격 링 ------------------------------------------------------ */
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 3; i++) {
    const p = clamp(k * 1.25 - i * .14, 0, 1);
    if (p <= 0) continue;
    const rr = u * (.16 + p * .95);
    ring(ctx, bx, by, rr, rr * .4, i === 0 ? sec : col, (1 - p) * .5 * A, 3 * (1 - p) + 1);
  }

  /* 공통 폭발 임팩트 스타 — 만화식 방사 광선 ------------------------- */
  if (k < .66) {
    const q = 1 - k / .66;
    const R = u * (.3 + blast * 1.15);
    ctx.strokeStyle = hexA('#ffffff', .55 * q);
    ctx.lineWidth = 3.4 * q + .8;
    ctx.beginPath();
    for (let i = 0; i < 16; i++) {
      const ang = (i / 16) * TAU + t * .3;
      const r1 = R * (i % 2 ? .58 : 1);
      ctx.moveTo(bx + Math.cos(ang) * R * .12, by + Math.sin(ang) * R * .12);
      ctx.lineTo(bx + Math.cos(ang) * r1, by + Math.sin(ang) * r1);
    }
    ctx.stroke();
    glow(ctx, bx, by, u * (.28 + blast * .5), sec, .55 * q);
    ctx.globalCompositeOperation = 'source-over';
  }
  ctx.globalCompositeOperation = 'source-over';

  switch (kind) {
    /* ---------------- 화염: 화염 소용돌이 + 폭발 불티 ------------------ */
    case 'fire': {
      ctx.globalCompositeOperation = 'lighter';
      // 솟구치는 화염 기둥
      const hgt = H * .62 * blast;
      if (hgt > 4) {
        const pg = ctx.createLinearGradient(0, by, 0, by - hgt);
        pg.addColorStop(0, hexA('#ffffff', .5 * A));
        pg.addColorStop(.25, hexA(sec, .55 * A));
        pg.addColorStop(.7, hexA(col, .38 * A));
        pg.addColorStop(1, hexA(col, 0));
        ctx.fillStyle = pg;
        const w0 = u * .28 * (1 + k), w1 = u * .1;
        ctx.beginPath();
        ctx.moveTo(bx - w0, by);
        ctx.quadraticCurveTo(bx - w1 * 2.2, by - hgt * .55, bx - w1 + Math.sin(t * 3) * u * .03, by - hgt);
        ctx.quadraticCurveTo(bx + w1 * 2.4, by - hgt * .5, bx + w0, by);
        ctx.closePath(); ctx.fill();
      }
      // 소용돌이 불꽃 덩어리
      for (let i = 0; i < 16; i++) {
        const p = (i / 16 + t * .12) % 1;
        const ang = i * 2.1 + t * 4.2;
        const rr = u * (.1 + p * .3);
        const px = bx + Math.cos(ang) * rr;
        const py = by - p * u * .72 * blast + Math.sin(ang) * rr * .3;
        const sz = u * .028 * (1.2 - p) * (1 + Math.sin(t * 14 + i) * .2);
        dot(ctx, px, py, Math.max(1, sz), i % 3 ? col : sec, .55 * (1 - p) * A);
      }
      glow(ctx, bx, by - u * .12, u * .34 * (1 + k * .5), sec, .35 * blast * A);
      break;
    }
    /* ---------------- 물: 대파도 + 물기둥 회오리 ---------------------- */
    case 'water': {
      ctx.globalCompositeOperation = 'lighter';
      // 밀려드는 대파도 (좌→우 크레스트)
      const sw = W * .52 * blast;
      for (let i = 0; i < 3; i++) {
        ctx.strokeStyle = hexA(i === 1 ? '#ffffff' : col, .5 * A * (1 - i * .2));
        ctx.lineWidth = u * (.05 - i * .012);
        ctx.beginPath();
        ctx.moveTo(bx - sw, by + u * .1);
        ctx.bezierCurveTo(bx - sw * .4, by - u * .34 * blast, bx + sw * .2, by - u * .3 * blast, bx + sw * .82, by + u * .06);
        ctx.stroke();
      }
      // 물기둥
      const hgt = H * .5 * blast;
      if (hgt > 4) {
        const pg = ctx.createLinearGradient(0, by, 0, by - hgt);
        pg.addColorStop(0, hexA(sec, .45 * A));
        pg.addColorStop(.6, hexA(col, .3 * A));
        pg.addColorStop(1, hexA(col, 0));
        ctx.fillStyle = pg;
        ctx.beginPath();
        ctx.moveTo(bx - u * .16, by);
        ctx.quadraticCurveTo(bx - u * .06, by - hgt * .6, bx + Math.sin(t * 4) * u * .06, by - hgt);
        ctx.quadraticCurveTo(bx + u * .1, by - hgt * .5, bx + u * .16, by);
        ctx.closePath(); ctx.fill();
      }
      // 물방울 비
      for (let i = 0; i < 20; i++) {
        const ang = i * 1.3 + t * 2;
        const rr = u * (.18 + ((i * 37) % 20) / 20 * .4);
        const px = bx + Math.cos(ang) * rr, py = by - Math.abs(Math.sin(ang)) * rr * .8 - u * .05;
        dot(ctx, px, py, u * .012 * (1.4 - k * .5), i % 2 ? '#ffffff' : col, .5 * (1 - k * .5) * A);
      }
      break;
    }
    /* ---------------- 전기: 다단 낙뢰 + 감전 구체 -------------------- */
    case 'thunder': {
      ctx.globalCompositeOperation = 'lighter';
      const bolt = (x0, y0, x1, y1, wob, wid, alpha, branch) => {
        ctx.strokeStyle = hexA(col, alpha);
        ctx.shadowColor = col; ctx.shadowBlur = 22;
        ctx.lineWidth = wid;
        ctx.beginPath(); ctx.moveTo(x0, y0);
        let px = x0, py = y0;
        const steps = 7;
        for (let i = 1; i <= steps; i++) {
          const ny = y0 + (y1 - y0) * (i / steps);
          const nx = x1 + (i === steps ? 0 : rnd(wob, -wob) * (1 - i / steps));
          ctx.lineTo(nx, ny); px = nx; py = ny;
        }
        ctx.stroke();
        if (branch) {
          ctx.lineWidth = wid * .45;
          ctx.beginPath(); ctx.moveTo(px, py);
          ctx.lineTo(px + rnd(wob * 1.5, -wob * 1.5), py + (y1 - y0) * .16);
          ctx.stroke();
        }
        ctx.shadowBlur = 0;
        ctx.strokeStyle = hexA('#ffffff', alpha * .9);
        ctx.lineWidth = wid * .3;
        ctx.stroke();
      };
      for (let i = 0; i < 5; i++) {
        const dx = (i - 2) * u * .26;
        bolt(bx + dx * .4, -u * .1, bx + dx, by, 18, (big ? 14 : 10) * A, .75 * A, true);
      }
      // 감전 구체
      glow(ctx, bx, by - u * .1, u * .3 * (1 + k * .4), sec, .5 * blast * A);
      // 회전하는 전류 링
      for (let i = 0; i < 2; i++) {
        ctx.strokeStyle = hexA(sec, .5 * A);
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        const rr = u * (.18 + k * .22) * (1 + i * .35);
        for (let s = 0; s <= 12; s++) {
          const ang = (s / 12) * TAU + t * 2.4 + i;
          const jr = rr * (1 + (s % 2 ? .14 : -.1));
          const px = bx + Math.cos(ang) * jr, py = by - u * .1 + Math.sin(ang) * jr * .7;
          s ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
        }
        ctx.stroke();
      }
      break;
    }
    /* ---------------- 풀: 잎날 폭풍 + 솔라 레이저 -------------------- */
    case 'grass': {
      ctx.globalCompositeOperation = 'lighter';
      // 솔라 레이저 (위→아래)
      const hgt = H * .7 * blast;
      const lg = ctx.createLinearGradient(0, by, 0, by - hgt);
      lg.addColorStop(0, hexA('#ffffff', .8 * A));
      lg.addColorStop(.3, hexA(sec, .7 * A));
      lg.addColorStop(1, hexA(col, .15 * A));
      ctx.fillStyle = lg;
      ctx.fillRect(bx - u * .07 * (1 - k * .3), by - hgt, u * .14 * (1 - k * .3), hgt);
      // 회전 잎날 폭풍
      for (let i = 0; i < 18; i++) {
        const ang = i * .9 + t * 5.2;
        const p = (i / 18 + t * .1) % 1;
        const rr = u * (.08 + p * .38);
        const px = bx + Math.cos(ang) * rr;
        const py = by - u * .05 - p * u * .6 * blast + Math.sin(ang) * rr * .3;
        ctx.save(); ctx.translate(px, py); ctx.rotate(ang + t * 3);
        ctx.fillStyle = hexA(i % 3 ? col : '#e8ffd0', .6 * A);
        ctx.beginPath();
        ctx.moveTo(u * .034, 0);
        ctx.quadraticCurveTo(0, -u * .017, -u * .034, 0);
        ctx.quadraticCurveTo(0, u * .017, u * .034, 0);
        ctx.fill(); ctx.restore();
      }
      // 뿌리 솟구침
      ctx.strokeStyle = hexA('#2f7a2a', .45 * A);
      ctx.lineWidth = u * .02;
      for (let i = 0; i < 4; i++) {
        const ang = i * 1.57 + .4;
        ctx.beginPath(); ctx.moveTo(bx, by);
        ctx.quadraticCurveTo(bx + Math.cos(ang) * u * .2, by - u * .1, bx + Math.cos(ang) * u * .34, by - u * .24 * blast);
        ctx.stroke();
      }
      break;
    }
    /* ---------------- 에스퍼: 염동 폭발 + 왜곡 링 -------------------- */
    case 'psy': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 6; i++) {
        const rr = u * (.08 + k * .5 - i * .03);
        if (rr <= 0) continue;
        ctx.strokeStyle = hexA(i % 2 ? sec : col, .5 * (1 - k * .6) * A);
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        ctx.ellipse(bx, by - u * .18, Math.max(1, rr), Math.max(1, rr * .62), t * (1 + i * .2) + i, 0, TAU);
        ctx.stroke();
      }
      // 부유 파편
      for (let i = 0; i < 8; i++) {
        const ang = i * .79 + t * .9;
        const rr = u * (.2 + k * .22);
        const px = bx + Math.cos(ang) * rr, py = by - u * .2 + Math.sin(ang) * rr * .6;
        ctx.save(); ctx.translate(px, py); ctx.rotate(ang + t);
        ctx.fillStyle = hexA(col, .55 * A);
        ctx.beginPath(); ctx.moveTo(0, -u * .02); ctx.lineTo(u * .014, 0); ctx.lineTo(0, u * .02); ctx.lineTo(-u * .014, 0); ctx.closePath(); ctx.fill();
        ctx.restore();
      }
      glow(ctx, bx, by - u * .18, u * .26 * (1 + k * .6), sec, .35 * A);
      // 세로 광선
      const vg = ctx.createLinearGradient(0, by - H * .5, 0, by + u * .1);
      vg.addColorStop(0, hexA(col, 0)); vg.addColorStop(.7, hexA(sec, .18 * A)); vg.addColorStop(1, hexA(sec, 0));
      ctx.fillStyle = vg;
      ctx.fillRect(bx - u * .3, by - H * .5, u * .6, H * .6);
      break;
    }
    /* ---------------- 고스트: 심연 개방 + 망령 손 ------------------- */
    case 'shadow': {
      ctx.globalCompositeOperation = 'source-over';
      // 검은 구체 + 밝은 보랏빛 심층
      const orb = ctx.createRadialGradient(bx, by - u * .16, 0, bx, by - u * .16, u * .34 * (1 + k * .5));
      orb.addColorStop(0, '#140a2a');
      orb.addColorStop(.42, hexA('#5a2fa8', .92));
      orb.addColorStop(.72, hexA(col, .6));
      orb.addColorStop(1, hexA(col, 0));
      ctx.fillStyle = orb;
      ctx.beginPath(); ctx.arc(bx, by - u * .16, u * .34 * (1 + k * .5), 0, TAU); ctx.fill();
      // 촉수
      for (let i = 0; i < 6; i++) {
        const ang = (i / 6) * TAU + t * .8;
        ctx.strokeStyle = hexA(i % 2 ? '#e6d4ff' : col, .75 * A);
        ctx.lineWidth = u * .024 * (1 - k * .3);
        ctx.beginPath();
        ctx.moveTo(bx + Math.cos(ang) * u * .08, by - u * .16 + Math.sin(ang) * u * .08);
        ctx.bezierCurveTo(
          bx + Math.cos(ang + .4) * u * .3, by - u * .16 + Math.sin(ang + .4) * u * .28,
          bx + Math.cos(ang - .3) * u * .5, by - u * .16 + Math.sin(ang - .3) * u * .5,
          bx + Math.cos(ang) * u * .72 * (1 + k * .2), by - u * .16 + Math.sin(ang) * u * .55
        );
        ctx.stroke();
      }
      // 보랏빛 균열 링 + 흰 심광
      ctx.globalCompositeOperation = 'lighter';
      ring(ctx, bx, by - u * .16, u * (.2 + k * .4), u * (.1 + k * .2), '#d9c4ff', .75 * (1 - k * .5) * A, 3);
      ring(ctx, bx, by - u * .16, u * (.28 + k * .5), u * (.14 + k * .24), '#b98bff', .4 * (1 - k * .5) * A, 1.8);
      glow(ctx, bx, by - u * .16, u * (.12 + k * .16), '#ffffff', .5 * (1 - k * .6) * A);
      break;
    }
    /* ---------------- 드래곤: 용의 궤적 + 운석 ---------------------- */
    case 'dragon': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 3; i++) {
        ctx.strokeStyle = hexA(i === 1 ? '#ffe08a' : col, .55 * (1 - k * .4) * A);
        ctx.lineWidth = u * (.02 - i * .004) * (1.4 - k);
        ctx.beginPath();
        for (let s = 0; s <= 20; s++) {
          const p = s / 20;
          const ang = p * TAU * .9 + t * 2 + i * 2.1;
          const rr = u * (.16 + p * .3) * (1 + k * .3);
          const px = bx + Math.cos(ang) * rr;
          const py = by - u * .18 + Math.sin(ang) * rr * .7;
          s ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
        }
        ctx.stroke();
      }
      // 떨어지는 운석
      for (let i = 0; i < 5; i++) {
        const p = clamp(blast - i * .08, 0, 1);
        if (p <= 0) continue;
        const px = bx + (i - 2) * u * .22;
        const py = by - u * (.9 - p * .75);
        dot(ctx, px, py, u * .022, sec, .7 * A);
        ctx.strokeStyle = hexA(col, .4 * A);
        ctx.lineWidth = u * .012;
        ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px - u * .02, py - u * .1); ctx.stroke();
      }
      break;
    }
    /* ---------------- 얼음: 빙결 결정 + 눈보라 --------------------- */
    case 'ice': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 7; i++) {
        const ang = i * .9 + .2;
        const hh = u * (.1 + (i % 3) * .05) * (1 + k);
        const px = bx + Math.cos(ang) * u * .16 * (1 + k * .5);
        const py = by + Math.sin(ang) * u * .08;
        ctx.fillStyle = hexA(i % 2 ? sec : col, .45 * A);
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px + u * .02, py - hh * .5);
        ctx.lineTo(px + Math.cos(ang) * hh * .4, py - hh);
        ctx.lineTo(px - u * .02, py - hh * .5);
        ctx.closePath(); ctx.fill();
      }
      for (let i = 0; i < 16; i++) {
        const p = (i / 16 + t * .18) % 1;
        dot(ctx, bx + Math.sin(i * 2.1 + t) * u * .4, by - p * u * .8, u * .01 * (1.4 - p), '#ffffff', .5 * (1 - p) * A);
      }
      break;
    }
    /* ---------------- 페어리: 별빛 폭격 + 마법진 ------------------- */
    case 'fairy': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 4; i++) {
        const rr = u * (.14 + k * .4 + i * .06);
        ctx.strokeStyle = hexA(i % 2 ? sec : col, .4 * (1 - k * .5) * A);
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.ellipse(bx, by - u * .15, rr, rr * .5, t * .6 + i, 0, TAU); ctx.stroke();
      }
      for (let i = 0; i < 12; i++) {
        const ang = i * .52 + t * 1.6;
        const rr = u * (.12 + ((i * 13) % 10) / 10 * .4) * (1 + k * .4);
        const px = bx + Math.cos(ang) * rr, py = by - u * .15 + Math.sin(ang) * rr * .6;
        const sz = u * .016 * (1.6 - k);
        ctx.fillStyle = hexA(i % 2 ? '#ffffff' : col, .8 * A);
        ctx.beginPath();
        for (let s = 0; s < 4; s++) {
          const aa = (s / 4) * TAU + t;
          s ? ctx.lineTo(px + Math.cos(aa) * sz, py + Math.sin(aa) * sz) : ctx.moveTo(px + Math.cos(aa) * sz, py + Math.sin(aa) * sz);
          const ab = aa + TAU / 8;
          ctx.lineTo(px + Math.cos(ab) * sz * .38, py + Math.sin(ab) * sz * .38);
        }
        ctx.closePath(); ctx.fill();
      }
      glow(ctx, bx, by - u * .15, u * .26 * (1 + k * .5), '#ffd6f2', .3 * A);
      break;
    }
    /* ---------------- 악: 흑염 참격 + 심연 ------------------------- */
    case 'dark': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 3; i++) {
        ctx.strokeStyle = hexA(i === 1 ? '#b98bff' : col, .55 * (1 - k * .4) * A);
        ctx.lineWidth = u * (.022 - i * .005) * (1.5 - k);
        ctx.beginPath();
        ctx.arc(bx, by - u * .16, u * (.2 + k * .34 + i * .05), -.9 + t * 2.2 + i * .5, 1.5 + t * 2.2 + i * .5);
        ctx.stroke();
      }
      const vg = ctx.createRadialGradient(bx, by - u * .16, 0, bx, by - u * .16, u * .4);
      vg.addColorStop(0, 'rgba(6,2,14,.8)'); vg.addColorStop(1, hexA(col, 0));
      ctx.fillStyle = vg;
      ctx.beginPath(); ctx.arc(bx, by - u * .16, u * .4, 0, TAU); ctx.fill();
      break;
    }
    /* ---------------- 강철: 금속 폭풍 + 칼날 ----------------------- */
    case 'steel': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 8; i++) {
        const ang = i * .785 + t * 2.4;
        const rr = u * (.12 + k * .3);
        const px = bx + Math.cos(ang) * rr, py = by - u * .16 + Math.sin(ang) * rr * .6;
        const len = u * .12 * (1.2 - k * .4);
        ctx.strokeStyle = hexA(i % 2 ? '#ffffff' : col, .7 * A);
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.moveTo(px - Math.cos(ang) * len, py - Math.sin(ang) * len);
        ctx.lineTo(px + Math.cos(ang) * len, py + Math.sin(ang) * len);
        ctx.stroke();
      }
      ring(ctx, bx, by - u * .16, u * (.18 + k * .4), u * (.09 + k * .2), '#dfe8f6', .45 * (1 - k * .5) * A, 2.4);
      break;
    }
    /* ---------------- 격투: 연격 충격 + 기백 ----------------------- */
    case 'fight': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 5; i++) {
        const p = clamp(blast - i * .1, 0, 1);
        if (p <= 0) continue;
        const R = u * (.16 + p * .42);
        const spikes = 10;
        ctx.strokeStyle = hexA(i % 2 ? sec : col, .5 * (1 - p) * A);
        ctx.lineWidth = 3 * (1 - p) + 1;
        ctx.beginPath();
        for (let s = 0; s < spikes; s++) {
          const ang = (s / spikes) * TAU + i * .3 + t;
          const r1 = R * (s % 2 ? .5 : 1);
          ctx.moveTo(bx + Math.cos(ang) * R * .2, by - u * .18 + Math.sin(ang) * R * .2);
          ctx.lineTo(bx + Math.cos(ang) * r1, by - u * .18 + Math.sin(ang) * r1);
        }
        ctx.stroke();
      }
      glow(ctx, bx, by - u * .18, u * .22 * (1 + k * .5), sec, .3 * A);
      break;
    }
    /* ---------------- 땅/바위: 대지 분쇄 + 낙석 -------------------- */
    case 'ground': case 'rock': {
      ctx.globalCompositeOperation = 'source-over';
      // 지면 균열
      ctx.strokeStyle = hexA('#1c1208', .7 * A);
      for (let i = 0; i < 7; i++) {
        const ang = i * .9 + .1;
        ctx.lineWidth = 3.2 * (1 - k * .5) + .8;
        ctx.beginPath(); ctx.moveTo(bx, by);
        let px = bx, py = by;
        for (let s = 1; s <= 4; s++) {
          px += Math.cos(ang) * u * .11 * (1 + k * .5) + rnd(u * .03, -u * .03);
          py += Math.sin(ang) * u * .045 * (1 + k * .5);
          ctx.lineTo(px, py);
        }
        ctx.stroke();
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 8; i++) {
        const ang = i * .79;
        const p = clamp(blast - (i % 3) * .1, 0, 1);
        const rr = u * (.12 + p * .3);
        const px = bx + Math.cos(ang) * rr;
        const py = by - u * (.18 + (i % 4) * .1) * p;
        ctx.fillStyle = hexA(i % 2 ? col : '#8a6a3a', .6 * A);
        ctx.save(); ctx.translate(px, py); ctx.rotate(ang + t * 1.5);
        ctx.beginPath();
        ctx.moveTo(0, -u * .03); ctx.lineTo(u * .026, -u * .006); ctx.lineTo(0, u * .03); ctx.lineTo(-u * .026, 0);
        ctx.closePath(); ctx.fill(); ctx.restore();
      }
      break;
    }
    /* ---------------- 독: 맹독 폭발 --------------------------------- */
    case 'poison': {
      ctx.globalCompositeOperation = 'lighter';
      glow(ctx, bx, by - u * .14, u * .34 * (1 + k * .4), col, .3 * A);
      for (let i = 0; i < 16; i++) {
        const p = (i / 16 + t * .25) % 1;
        const px = bx + Math.sin(i * 1.7 + t * 1.4) * u * (.1 + p * .28);
        const py = by - p * u * .62 * blast;
        ctx.strokeStyle = hexA(i % 2 ? sec : col, .55 * (1 - p) * A);
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.arc(px, py, u * .014 * (1.5 - p), 0, TAU); ctx.stroke();
      }
      ring(ctx, bx, by, u * (.18 + k * .4), u * (.09 + k * .2), col, .4 * (1 - k * .6) * A, 2.4);
      break;
    }
    /* ---------------- 벌레: 군무 폭풍 ------------------------------- */
    case 'bug': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 20; i++) {
        const ang = i * .5 + t * 3.6;
        const rr = u * (.1 + ((i * 7) % 12) / 12 * .34) * (1 + k * .3);
        const px = bx + Math.cos(ang) * rr, py = by - u * .16 + Math.sin(ang) * rr * .65;
        dot(ctx, px, py, u * .011, i % 3 ? col : sec, .6 * A);
      }
      ring(ctx, bx, by, u * (.16 + k * .36), u * (.08 + k * .18), sec, .3 * (1 - k * .5) * A, 1.8);
      break;
    }
    /* ---------------- 비행: 폭풍 깃털 ------------------------------- */
    case 'flying': {
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 4; i++) {
        ctx.strokeStyle = hexA(i === 1 ? '#ffffff' : col, .45 * (1 - k * .4) * A);
        ctx.lineWidth = 3 * (1 - k) + .8;
        ctx.beginPath();
        ctx.arc(bx, by - u * .18, u * (.18 + k * .4 + i * .06), -1.2 + t * 1.5, .6 + t * 1.5);
        ctx.stroke();
      }
      for (let i = 0; i < 8; i++) {
        const ang = i * .79 + t;
        const rr = u * (.14 + k * .3);
        const px = bx + Math.cos(ang) * rr, py = by - u * .18 + Math.sin(ang) * rr * .5;
        ctx.strokeStyle = hexA(sec, .4 * A);
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.moveTo(px, py); ctx.quadraticCurveTo(px + u * .04, py - u * .03, px + u * .08, py); ctx.stroke();
      }
      break;
    }
    /* ---------------- 범용: 3단 폭발 -------------------------------- */
    default: {
      ctx.globalCompositeOperation = 'lighter';
      const R = u * (.2 + k * .7);
      glow(ctx, bx, by - u * .16, u * .3 * (1 + k * .6), sec, .35 * A);
      ring(ctx, bx, by - u * .16, R, R * .62, sec, .5 * (1 - k) * A, 3 * (1 - k) + 1);
      ring(ctx, bx, by - u * .16, R * .66, R * .4, col, .4 * (1 - k) * A, 2 * (1 - k) + 1);
      for (let i = 0; i < 14; i++) {
        const ang = (i / 14) * TAU + t * .4;
        const r1 = u * (.18 + blast * .4);
        ctx.strokeStyle = hexA(i % 2 ? col : sec, .5 * (1 - k) * A);
        ctx.lineWidth = 2.2 * (1 - k) + .8;
        ctx.beginPath();
        ctx.moveTo(bx + Math.cos(ang) * r1 * .3, by - u * .16 + Math.sin(ang) * r1 * .3);
        ctx.lineTo(bx + Math.cos(ang) * r1, by - u * .16 + Math.sin(ang) * r1);
        ctx.stroke();
      }
      break;
    }
  }

  /* 마무리: 화면 전체 섬광 잔광 --------------------------------------- */
  if (k < .12) {
    ctx.globalCompositeOperation = 'lighter';
    ctx.fillStyle = hexA('#ffffff', .18 * (1 - k / .12));
    ctx.fillRect(0, 0, W, H);
  }
  ctx.restore();
}
