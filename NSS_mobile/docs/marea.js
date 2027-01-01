// The "tide" after unlocking: tomato sauce rises over the screen, the app is drawn under it, and the sauce goes down to show it.
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);
const seg = (t, a, b) => Math.max(0, Math.min(1, (t - a) / (b - a)));
const rnd = (i) => { const x = Math.sin(i * 127.1 + 3) * 43758.5453; return x - Math.floor(x); };

function frame(p, w, h) {
  const full = h + 120, up = ease(seg(p, 0, 0.48)), down = ease(seg(p, 0.56, 1));
  const top = h + 60 - full * up + full * down, bottom = h + 60 + full * down;
  const edge = (y, amp, len, speed, step) => {
    let d = "";
    for (let i = 0; i <= 40; i++) { const x = (step > 0 ? i : 40 - i) * w / 40; d += `L${x} ${y + amp * Math.sin(x / len + p * speed)}`; }
    return d;
  };
  const tide = (dy, amp, len, speed, color) => `<path d="M0 ${bottom}${edge(top + dy, amp, len, speed, 1)}${edge(bottom + dy * 0.5, amp, len * 1.3, speed, -1)}Z" fill="${color}"/>`;
  let out = tide(-26, 20, 44, -16, "#a92015") + tide(0, 15, 36, 20, "#c93720");
  for (let i = 0; i < 46; i++) {
    const x = rnd(i) * w + 5 * Math.sin(p * 18 + i), y = top + 34 + rnd(i + 60) * h - 60 * p;
    if (y > bottom - 20) continue;
    out += i % 3 ? `<ellipse cx="${x}" cy="${y}" rx="3" ry="4.5" fill="#f6d27a" transform="rotate(${i * 41 + p * 200} ${x} ${y})"/>`
      : `<circle cx="${x}" cy="${y}" r="${3 + rnd(i + 9) * 7}" fill="none" stroke="#f4775a" stroke-width="2"/>`;
  }
  return out;
}

/** swap() draws the next screen while the sauce covers everything. A tap skips; with no animations it only swaps. */
export function marea(swap, { still = false, duration = 1700 } = {}) {
  if (still || document.hidden) return Promise.resolve(swap());
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), w = innerWidth, h = innerHeight;
  svg.setAttribute("class", "marea");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("preserveAspectRatio", "none");
  document.body.append(svg);
  let swapped = false, next;
  const show = () => { if (!swapped) { swapped = true; next = swap(); } };
  return new Promise((done) => {
    let start, id, timer;
    const end = () => { cancelAnimationFrame(id); clearTimeout(timer); show(); svg.remove(); done(next); };
    svg.addEventListener("click", end);
    const tick = (now) => {
      start ??= now;
      const p = Math.min(1, (now - start) / duration);
      svg.innerHTML = frame(p, w, h);
      if (p >= 0.52) show();
      if (p < 1) id = requestAnimationFrame(tick); else end();
    };
    timer = setTimeout(end, duration + 1500);                // frames can stop (screen off): the app must not stay covered
    id = requestAnimationFrame(tick);
  });
}
