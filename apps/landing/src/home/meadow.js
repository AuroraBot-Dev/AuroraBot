// 草地固定在坡面上，草茎按时间和位置随风摆动。指针只影响远景与人物。
export function landscape(host, canvas, sky, figure, spirit, stars) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const ctx = canvas.getContext('2d');
  let depth;
  let h;
  let last = -100;
  let lift = 0;
  let move = 0;
  let raf = 0;
  let stems = [];
  let scale;
  let visible = false;
  let w;
  let x = 0;
  let y = 0;
  const clamp = (n) => Math.min(1, Math.max(-1, n));
  const flower = 3;
  const ground = (u) => depth * (0.93 - 0.44 * u * u - 0.026 * Math.sin(7 * u - 2) - 0.012 * Math.cos(19 * u));
  function resize() {
    w = host.clientWidth;
    h = host.clientHeight;
    depth = h * 0.38;
    const dpr = Math.min(devicePixelRatio, 2);
    canvas.width = Math.ceil(w * dpr);
    canvas.height = Math.ceil(depth * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    scale = Math.min(h / 860, Math.max(0.61, w / 930), 1.6);
    const bounds = canvas.getBoundingClientRect();
    const controls = [...host.querySelectorAll('.utilities button')].map((button) => button.getBoundingClientRect());
    stems = plant().filter((s) => {
      if (s.layer !== flower) return true;
      // 花头在风中摆动时也要给播放键和看风景按钮留出空间。
      const cx = bounds.left + s.x + (s.lean + 0.12) * s.len;
      const cy = bounds.top + s.b - s.len * 0.9;
      const margin = s.len * 0.3 + s.thick;
      return !controls.some(
        ({ left, right, top, bottom }) =>
          cx > left - margin && cx < right + margin && cy > top - 12 && cy < bottom + 12,
      );
    });
    draw(0);
  }

  function plant() {
    let seed = 53;
    const rnd = () => (seed = (seed * 16_807) % 2_147_483_647) / 2_147_483_647;
    const plants = [];
    for (let layer = 0; layer < 3; layer++) {
      const count = Math.round((w + 100) / 2.8);
      for (let i = 0; i < count; i++) {
        const x = rnd() * (w + 110) - 55;
        const u = x / w;
        const height = (14 + rnd() ** 2.2 * 71) * scale * (0.65 + Math.max(0, u) * 0.6);
        plants.push({
          x,
          b: ground(u) + rnd() * (layer === 2 ? depth * 0.22 : 15) + layer * 8 * scale,
          len: height,
          lean: rnd() * 0.8 - 0.2,
          thick: (1 + rnd() * 4) * scale,
          t: rnd() * 3,
          layer,
          tint: Math.floor(rnd() * 4),
        });
      }
    }
    for (const center of [0.01, 0.215, 0.32, 0.51, 0.68, 0.825, 0.94]) {
      for (let i = 0; i < 5; i++) {
        const u = center + (rnd() - 0.5) * 0.095;
        plants.push({
          x: u * w,
          b: ground(u) + 18 * scale,
          len: (25 + rnd() * 65) * scale,
          lean: rnd() * 0.45 - 0.16,
          thick: (3 + rnd() * 6) * scale,
          t: rnd() * 2,
          layer: flower,
          tint: Math.floor(rnd() * 3),
        });
      }
    }
    // 由坡顶向近处散布叶丛，前排遮住后排的茎根。
    for (let row = 1; row <= 3; row++) {
      for (let x = -32; x < w + 32; x += (11 + rnd() * 18) * scale) {
        const u = x / w;
        const y = ground(u) + ((depth - ground(u)) * (row + rnd() * 0.5)) / 3;
        const size = (0.62 + row * 0.2) * scale * (0.55 + Math.max(0, u) * 0.52);
        const phase = rnd() * 2;
        const count = 4 + Math.floor(rnd() * 4);
        for (let i = 0; i < count; i++) {
          plants.push({
            x: x + (rnd() - 0.5) * 14 * size,
            b: y,
            len: (16 + rnd() * 45) * size,
            lean: (i / count) * 1.62 - 0.58,
            thick: (2 + rnd() * 6) * size,
            t: phase + rnd() * 0.4,
            layer: 3 + row,
            tint: Math.floor(rnd() * 4),
          });
        }
        if (u > 0.2 && rnd() < 0.22) {
          for (let i = 0; i < 3; i++) {
            plants.push({
              x: x + (rnd() - 0.5) * 26 * size,
              b: y,
              len: (24 + rnd() * 36) * size,
              lean: rnd() * 0.95 - 0.33,
              thick: (3 + rnd() * 5.5) * size,
              t: phase,
              layer: flower,
              tint: 1 + Math.floor(rnd() * 3),
            });
          }
        }
      }
    }
    return plants;
  }

  const colors = [
    ['#5176b8', '#6a90cb', '#587fed', '#87abd9'],
    ['#244a8e', '#193e85', '#3764b6', '#4974bc'],
    ['#102667', '#16347b', '#1c3e85', '#132d6a'],
    ['#fffaff', '#a3c8ff', '#739fff', '#b4acff'],
    ['#163677', '#274b97', '#284c9c', '#4169af'],
    ['#0b2254', '#193875', '#102861', '#284987'],
    ['#081a44', '#11285b', '#0a204c', '#17326b'],
  ];

  function draw(t) {
    ctx.clearRect(0, 0, w, depth);
    const base = ctx.createLinearGradient(0, depth * 0.5, 0, depth);
    base.addColorStop(0, '#345fa9');
    base.addColorStop(1, '#081944');
    ctx.fillStyle = base;
    ctx.beginPath();
    ctx.moveTo(-55, depth + 4);
    for (let a = -55; a <= w + 65; a += 6) ctx.lineTo(a, ground(a / w) + 3 * Math.sin(a * 0.24));
    ctx.lineTo(w + 65, depth + 6);
    ctx.fill();
    for (const s of stems) {
      const { x: a, b, len: l, thick: r, layer: k } = s;
      const bend = s.lean + 0.17 * Math.sin(t * 1.75 - a * 0.008 + s.t) + 0.12 * Math.cos(t * 2.7 + a * 0.019);
      const dx = l * (bend + 0.12);
      const dy = l * (0.97 - Math.min(0.33, Math.abs(dx / l) * 0.18));
      const endX = a + dx;
      const endY = b - dy;
      ctx.beginPath();
      ctx.moveTo(a, b);
      ctx.quadraticCurveTo(a + dx * 0.18 - r, b - dy * 0.65, endX, endY);
      if (k === flower) {
        ctx.lineWidth = 1.35 * scale;
        ctx.strokeStyle = '#8faeee';
        ctx.stroke();
        ctx.save();
        ctx.translate(endX, endY);
        ctx.rotate((0.7 * dx) / l - 0.3);
        ctx.scale(1, 0.6 + s.t * 0.17);
        ctx.fillStyle = colors[k][s.tint];
        ctx.beginPath();
        for (let j = 0; j < 7; j++) {
          ctx.rotate((Math.PI * 2) / 7);
          ctx.moveTo(r * 0.32, r * 0.64);
          ctx.ellipse(0, r * 0.64, r * 0.32, r * 0.66, 0, 0, Math.PI * 2);
        }
        ctx.fill();
        ctx.fillStyle = '#ffda87';
        ctx.beginPath();
        ctx.arc(0, 0, r * 0.32, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      } else {
        ctx.quadraticCurveTo(a + dx * 0.18 + r, b - dy * 0.65, a + (k > flower ? 0 : r), b + 1);
        ctx.fillStyle = colors[k][s.tint];
        ctx.fill();
      }
    }
  }

  function tick(t) {
    if (!visible || reduced.matches) return;
    raf = requestAnimationFrame(tick);
    if (t - last < 28) return;
    last = t;
    move += (x - move) * 0.11;
    lift += (y - lift) * 0.11;
    const offset = window.scrollY;
    const u = move * Math.min(1, w / 1000 + 0.23);
    const v = lift;
    sky.style.transform = `translate3d(${-u * 11}px,${-v * 8 + offset * 0.21}px,0)`;
    stars.style.transform = `translate3d(${-u * 18}px,${-v * 12 + offset * 0.14}px,0)`;
    figure.style.transform = `translate3d(${-u * 26}px,${-v * 13 + offset * 0.06}px,0)`;
    spirit.style.transform = `translate3d(${-u * 42}px,${-v * 23 + offset * 0.05}px,0)`;
    draw(t / 1000);
  }
  function pointer(e) {
    x = clamp((e.clientX / w) * 2 - 1);
    y = clamp(((e.clientY + scrollY) / h) * 2 - 1);
  }
  function reset() {
    x = 0;
    y = 0;
  }
  function start() {
    cancelAnimationFrame(raf);
    if (reduced.matches) {
      for (const el of [sky, stars, figure, spirit]) el.style.transform = '';
      draw(0);
    } else if (visible) raf = requestAnimationFrame(tick);
  }
  const seen = new IntersectionObserver((entries) => {
    visible = entries[0].isIntersecting;
    start();
  });
  const sizes = new ResizeObserver(resize);
  resize();
  sizes.observe(host);
  seen.observe(host);
  host.addEventListener('pointermove', pointer);
  host.addEventListener('pointerdown', pointer);
  host.addEventListener('pointerleave', reset);
  reduced.addEventListener('change', start);
  return () => {
    cancelAnimationFrame(raf);
    seen.disconnect();
    sizes.disconnect();
    reduced.removeEventListener('change', start);
    host.removeEventListener('pointermove', pointer);
    host.removeEventListener('pointerdown', pointer);
    host.removeEventListener('pointerleave', reset);
  };
}
