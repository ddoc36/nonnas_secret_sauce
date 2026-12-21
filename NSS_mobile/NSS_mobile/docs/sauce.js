// "The sauce is rising": shown during the last 10 seconds before the auto-lock.
// Tomato sauce fills the screen from the bottom up; the surface sways in layered waves, bubbles rise and pop.
// Any touch or key makes it drain away. When it reaches the top the app locks and the sauce drains,
// uncovering the unlock screen. Drawn on a <canvas> in the browser's top layer, so it covers open windows too.

const TAU = Math.PI * 2;
const ease = (x) => 0.5 - 0.5 * Math.cos(Math.PI * Math.min(1, Math.max(0, x)));      // smooth start and end
const easeIn = (x) => x * x * (3 - 2 * x);

/**
 * progress(): 0..1 how far the rise should be right now (from the idle time); < 0 means "the person is back".
 * onFull(): called once when the sauce reaches the top (it should lock the app). Returns a controller with stop().
 */
export function sauceRise({ progress, onFull, onGone }) {
  const host = document.createElement("div");
  host.className = "sauce-rise";
  host.setAttribute("aria-hidden", "true");
  const canvas = document.createElement("canvas");
  host.append(canvas);
  if (host.showPopover) { host.popover = "manual"; document.body.append(host); try { host.showPopover(); } catch { /* shown as a fixed layer */ } }
  else document.body.append(host);
  const ctx = canvas.getContext("2d");

  let W = 0, H = 0, dpr = 1;
  const resize = () => {
    dpr = Math.min(window.devicePixelRatio || 1, 1.75);
    W = innerWidth; H = innerHeight;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = `${W}px`; canvas.style.height = `${H}px`;
  };
  resize();
  addEventListener("resize", resize);

  // little pieces in the sauce (tomato skin, herbs) that drift with it
  const flecks = Array.from({ length: 46 }, (_, i) => ({
    x: Math.random(), d: 0.04 + Math.random() * 0.96, r: 0.8 + Math.random() * 1.8, v: (Math.random() - 0.5) * 0.012,
    c: i % 9 === 0 ? "rgba(78,154,60,.75)" : i % 3 === 0 ? "rgba(255,150,110,.35)" : "rgba(80,10,4,.55)", ph: Math.random() * TAU,
  }));
  const bubbles = [], pops = [], bumps = [];
  let mode = "rise", level = 0, from = 0, modeStart = 0, last = performance.now(), t0 = last, spawn = 0, raf = 0, done = false;

  // the surface height (in CSS px, positive = up) at x
  const AMP = () => 7 + 5 * Math.min(1, level * 1.5);
  const surface = (x, t, phase = 0) => {
    const a = AMP();
    let y = a * (0.55 * Math.sin(x * 0.011 + t * 1.6 + phase) + 0.3 * Math.sin(x * 0.027 - t * 2.3 + 1.3 + phase)
      + 0.15 * Math.sin(x * 0.061 + t * 3.1 + phase * 2));
    y += 6 * Math.sin(t * 0.7 + phase) * (x / W - 0.5) * 2;                          // the whole surface slowly tilts
    for (const b of bumps) { const dx = (x - b.x) / b.w; y += b.h * Math.exp(-dx * dx); }   // a bubble pushing the skin up
    return y;
  };

  const path = (top, t, phase) => {
    ctx.beginPath();
    ctx.moveTo(0, H + 2);
    for (let x = 0; x <= W + 8; x += 8) ctx.lineTo(x, top - surface(x, t, phase));
    ctx.lineTo(W, H + 2);
    ctx.closePath();
  };

  const frame = (now) => {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    const t = (now - t0) / 1000;
    const p = progress();
    if (mode === "rise") {
      if (p < 0) { mode = "drain"; from = level; modeStart = now; }
      else {
        level = ease(p);
        if (p >= 1) { mode = "full"; modeStart = now; level = 1; }
      }
    } else if (mode === "full") {
      if (now - modeStart > 260 && !done) {
        done = true; onFull?.();
        mode = "reveal"; from = 1; modeStart = now + 120;                              // lock happens under the sauce, then it drains
      }
    } else {
      const dur = mode === "reveal" ? 1150 : 650;
      const k = Math.max(0, (now - modeStart) / dur);
      level = from * (1 - easeIn(Math.min(1, k)));
      if (k >= 1) return stop(true);
    }

    // where the surface is: from below the bottom edge to above the top edge (waves included)
    const top = H + 14 - level * (H + 40);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    if (top < H + 12) {
      // back layer: darker, a little higher and out of phase, gives depth
      path(top - 7, t * 0.9, 2.1);
      ctx.fillStyle = "#7A1209"; ctx.fill();
      // main body
      const g = ctx.createLinearGradient(0, Math.max(top - 20, -40), 0, H);
      g.addColorStop(0, "#EE5433"); g.addColorStop(0.08, "#D8361F"); g.addColorStop(0.45, "#B3220F"); g.addColorStop(1, "#6E0F06");
      path(top, t, 0);
      ctx.fillStyle = g; ctx.fill();
      // soft light just under the skin
      ctx.save(); ctx.clip();
      const sh = ctx.createLinearGradient(0, top - 14, 0, top + 46);
      sh.addColorStop(0, "rgba(255,170,130,.38)"); sh.addColorStop(1, "rgba(255,170,130,0)");
      ctx.fillStyle = sh; ctx.fillRect(0, top - 20, W, 70);
      // flecks
      for (const f of flecks) {
        f.x = (f.x + f.v * dt + 1) % 1;
        const fx = f.x * W, fy = top + 10 + f.d * (H - top) + 3 * Math.sin(t * 1.3 + f.ph);
        if (fy > top - surface(fx, t) + 3 && fy < H + 4) { ctx.beginPath(); ctx.arc(fx, fy, f.r, 0, TAU); ctx.fillStyle = f.c; ctx.fill(); }
      }
      // bubbles
      spawn += dt * (mode === "rise" || mode === "full" ? 9 : 3) * Math.max(0.3, level);
      while (spawn > 1) {
        spawn -= 1;
        const depth = H - top;
        if (depth > 30) bubbles.push({ x: 10 + Math.random() * (W - 20), y: top + 20 + Math.random() * depth, r: 1.5 + Math.random() * 5.5,
          v: 30 + Math.random() * 70, ph: Math.random() * TAU });
      }
      for (let i = bubbles.length - 1; i >= 0; i--) {
        const b = bubbles[i];
        b.y -= b.v * dt * (1 + b.r / 8); b.x += Math.sin(t * 3 + b.ph) * 0.35;
        const sy = top - surface(b.x, t);
        if (b.y - b.r <= sy) {                                                         // it reached the skin: blub
          bubbles.splice(i, 1);
          if (b.r > 2.5) { bumps.push({ x: b.x, w: b.r * 2.6, h: 0, life: 0, max: b.r * 0.9 }); pops.push({ x: b.x, r: b.r, life: 0 }); }
          continue;
        }
        ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, TAU);
        ctx.fillStyle = "rgba(255,120,90,.22)"; ctx.fill();
        ctx.lineWidth = 1; ctx.strokeStyle = "rgba(255,200,170,.45)"; ctx.stroke();
        ctx.beginPath(); ctx.arc(b.x - b.r * 0.35, b.y - b.r * 0.35, b.r * 0.28, 0, TAU); ctx.fillStyle = "rgba(255,235,220,.6)"; ctx.fill();
      }
      ctx.restore();
      // the glossy line of the surface
      ctx.beginPath();
      for (let x = 0; x <= W + 8; x += 8) { const y = top - surface(x, t); if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
      ctx.lineWidth = 2.2; ctx.strokeStyle = "rgba(255,190,160,.55)"; ctx.stroke();
      // bubbles popping on the surface: a dome that rises and collapses, and a small ring
      for (let i = bumps.length - 1; i >= 0; i--) {
        const b = bumps[i]; b.life += dt;
        const k = b.life / 0.45; b.h = b.max * Math.sin(Math.PI * Math.min(1, k));
        if (k >= 1) bumps.splice(i, 1);
      }
      for (let i = pops.length - 1; i >= 0; i--) {
        const o = pops[i]; o.life += dt;
        const k = o.life / 0.35;
        if (k >= 1) { pops.splice(i, 1); continue; }
        const y = top - surface(o.x, t);
        ctx.beginPath(); ctx.ellipse(o.x, y, o.r * (1 + 2.2 * k), o.r * 0.45 * (1 + k), 0, 0, TAU);
        ctx.lineWidth = 1.4; ctx.strokeStyle = `rgba(255,210,185,${0.6 * (1 - k)})`; ctx.stroke();
      }
    }
    raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);

  function stop(gone = false) {
    cancelAnimationFrame(raf);
    removeEventListener("resize", resize);
    try { host.hidePopover?.(); } catch { /* already hidden */ }
    host.remove();
    if (gone) onGone?.();
  }
  return { stop, get mode() { return mode; } };
}
