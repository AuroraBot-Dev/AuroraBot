// 按固定种子布置草茎，风和指针只改变每帧的弯曲幅度。
export function landscape(host, canvas, sky, figure, spirit, stars) {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const ctx = canvas.getContext('2d');
  let depth;
  let dpr;
  let gust = 0;
  let h;
  let last = -100;
  let lift = 0;
  let move = 0;
  let raf = 0;
  let stems = [];
  let visible = false;
  let w;
  let x = 0;
  let y = 0;
  let seed = 53;
  const rnd = () => (seed = (seed * 16_807) % 2_147_483_647) / 2_147_483_647;
  const clamp = (n) => Math.min(1, Math.max(-1, n));
  const slope = (u) => 0.06 + 0.45 * u * u + 0.045 * Math.sin(4 * u - 1.4);
  function resize() {
    w = host.clientWidth;
    h = host.clientHeight;
    depth = h * 0.38;
    dpr = Math.min(devicePixelRatio, 2);
    canvas.width = Math.ceil((w + 110) * dpr);
    canvas.height = Math.ceil(depth * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 55, 0);
    seed = 53;
    stems = [];
    const scale = Math.min(h / 860, Math.max(0.61, w / 930), 1.6);
    for (let layer = 0; layer < 3; layer++) {
      const count = Math.round((w + 100) / 2.5);
      for (let i = 0; i < count; i++) {
        const x = rnd() * (w + 110) - 55;
        const u = x / w;
        const height = (14 + rnd() ** 2.2 * 71) * scale * (0.65 + Math.max(0, u) * 0.6);
        stems.push({
          x,
          b: depth * (1 - slope(u)) + rnd() * (layer === 2 ? depth * 0.3 : 15) + layer * 8 * scale,
          len: height,
          lean: rnd() * 0.8 - 0.2,
          thick: (1 + rnd() * 4) * scale,
          t: rnd() * 3,
          layer,
          tint: Math.floor(rnd() * 4),
        });
      }
    }
    for (const center of [0.045, 0.23, 0.315, 0.54, 0.68, 0.82, 0.95, 1.005]) {
      for (let i = 0; i < 5; i++) {
        const u = center + (rnd() - 0.5) * 0.095;
        stems.push({
          x: u * w,
          b: depth * (1 - slope(u)) + 18 * scale,
          len: (25 + rnd() * 65) * scale,
          lean: rnd() * 0.45 - 0.16,
          thick: (3 + rnd() * 6) * scale,
          t: rnd() * 2,
          layer: 3,
          tint: Math.floor(rnd() * 3),
        });
      }
    }
    draw(0);
  }
  const colors = [
    ['#5176b8', '#6a90cb', '#587fed', '#87abd9'],
    ['#244a8e', '#193e85', '#3764b6', '#4974bc'],
    ['#102667', '#16347b', '#1c3e85', '#132d6a'],
  ];
  function draw(t) {
    ctx.clearRect(-55, 0, w + 110, depth);
    const base = ctx.createLinearGradient(0, depth * 0.5, 0, depth);
    base.addColorStop(0, '#345fa9');
    base.addColorStop(1, '#081944');
    ctx.fillStyle = base;
    ctx.beginPath();
    ctx.moveTo(-55, depth + 4);
    for (let a = -55; a <= w + 65; a += 6) ctx.lineTo(a, depth * (1 - slope(a / w)) + 3 * Math.sin(a * 0.24));
    ctx.lineTo(w + 65, depth + 6);
    ctx.fill();
    for (const s of stems) {
      const { x: a, b, len: l, thick: r, layer: k } = s;
      const bend = s.lean + 0.17 * Math.sin(t * 1.75 - a * 0.008 + s.t) + 0.12 * Math.cos(t * 2.7 + a * 0.019);
      const push = gust * Math.exp(-(((a - (x + 1) * w * 0.5) / 132) ** 2));
      const dx = l * (bend + 0.12 + push * 0.68);
      const dy = l * (0.97 - Math.min(0.33, Math.abs(dx / l) * 0.18));
      const endX = a + dx;
      const endY = b - dy;
      ctx.beginPath();
      ctx.moveTo(a, b);
      ctx.quadraticCurveTo(a + dx * 0.18 - r, b - dy * 0.65, endX, endY);
      if (k === 3) {
        ctx.lineWidth = 1.6;
        ctx.strokeStyle = '#87a4d6';
        ctx.stroke();
        ctx.save();
        ctx.translate(endX, endY);
        ctx.rotate((0.7 * dx) / l - 0.3);
        ctx.scale(1, 0.6 + s.t * 0.17);
        for (let j = 0; j < 7; j++) {
          ctx.rotate((Math.PI * 2) / 7);
          ctx.fillStyle = ['#f7fbff', '#9cbaff', '#79a5ff'][s.tint];
          ctx.beginPath();
          ctx.ellipse(0, r * 0.64, r * 0.32, r * 0.66, 0, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.fillStyle = '#ffda87';
        ctx.beginPath();
        ctx.arc(0, 0, r * 0.32, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      } else {
        ctx.quadraticCurveTo(a + dx * 0.18 + r, b - dy * 0.65, a + r, b + 1);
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
    gust *= 0.935;
    const offset = window.scrollY;
    const u = move * Math.min(1, w / 1000 + 0.23);
    const v = lift;
    sky.style.transform = `translate3d(${-u * 11}px,${-v * 8 + offset * 0.21}px,0)`;
    stars.style.transform = `translate3d(${-u * 18}px,${-v * 12 + offset * 0.14}px,0)`;
    figure.style.transform = `translate3d(${-u * 26}px,${-v * 13 + offset * 0.06}px,0)`;
    spirit.style.transform = `translate3d(${-u * 42}px,${-v * 23 + offset * 0.05}px,0)`;
    canvas.style.transform = `translate3d(${-u * 49}px,${-v * 8}px,0)`;
    draw(t / 1000);
  }
  function pointer(e) {
    const tx = clamp((e.clientX / w) * 2 - 1);
    gust = Math.min(0.94, gust + Math.abs(tx - x) * 1.4 + 0.03);
    x = tx;
    y = clamp(((e.clientY + scrollY) / h) * 2 - 1);
  }
  function reset() {
    x = 0;
    y = 0;
  }
  function start() {
    cancelAnimationFrame(raf);
    if (reduced.matches) {
      for (const el of [sky, stars, figure, spirit, canvas]) el.style.transform = '';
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
