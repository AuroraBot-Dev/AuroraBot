// 天色按全页滚动进度变化，独立于当前插画和各章分界。
const colors = [
  // 进度、环境光、地平线辉光
  [-0.13, '081944', '1c418d'],
  [-0.06, '597fb9', 'cc93b8'],
  [0, 'ffe9d9', 'ffaca1'],
  [0.14, 'fff9f0', 'ffd68a'],
  [0.3, 'ebf5ff', 'a2cde7'],
  [0.39, 'c4d9f0', '749bcb'],
  [0.45, '9daccf', 'ffb9a7'],
  [0.53, '243f7c', 'ba7eb0'],
  [0.63, '091c46', '2588b5'],
  [0.69, '1a3163', '676fcb'],
  [0.75, '866fa0', 'ff967d'],
  [0.82, 'ffe0d6', 'ffab7c'],
  [0.93, 'fff6ee', 'ffd6ae'],
  [1.15, 'e6f6ff', '9fd9eb'],
  [1.33, 'f8f6ff', 'e2c8ff'],
  [1.45, 'dceaff', '80ceff'],
  [1.55, '345596', '6478c7'],
  [1.6, '091d4f', '10bece'],
].map(([at, a, b]) => [at, rgb(a), rgb(b)]);

function rgb(hex) {
  return hex.match(/../g).map((x) => Number.parseInt(x, 16));
}
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
const clamp = (x) => Math.min(1, Math.max(0, x));
function ease(x) {
  x = clamp(x);
  return x * x * (3 - 2 * x);
}
function light(rgb) {
  const [r, g, b] = rgb.map((v) => (v < 11 ? v / 3294.6 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function atmosphere(page, story) {
  const layer = page.querySelector('.atmosphere');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  let current;
  let frame = 0;
  let lastTime;
  let target;
  function render(t) {
    let i = 1;
    while (i < colors.length - 1 && t > colors[i][0]) i++;
    const [end, to, high] = colors[i];
    const [start, from, low] = colors[i - 1];
    const f = ease((t - start) / (end - start));
    const base = mix(from, to, f);
    const horizon = mix(low, high, f);
    const l = light(base);
    const depth = ease((0.35 - l) / 0.3);
    const set = (name, value) => layer.style.setProperty(`--${name}`, value);
    set('ambient', `rgb(${base})`);
    set('glow', `rgb(${horizon})`);
    set('drift', `${(Math.sin(t * 6.5) * 26 + 32).toFixed(2)}%`);
    set('stars', depth);
    set('arc', ease((t - 0.47) / 0.14) * (1 - ease((t - 0.68) / 0.1)));
    set('veil', ease((t - 1.52) / 0.08));
    set('bloom', 0.12 + 0.88 * ease(Math.abs(l - 0.18) * 5));
    page.classList.toggle('twilight', l < 0.18);
    page.classList.toggle('half-light', l > 0.105 && l < 0.35);
  }
  function draw(time) {
    frame = 0;
    const elapsed = Math.max(0, time - lastTime);
    lastTime = time;
    if (reduce.matches || Math.abs(current - target) < 0.0002) current = target;
    else current += (target - current) * (1 - Math.exp(-elapsed / 62));
    render(current);
    if (current !== target) frame = requestAnimationFrame(draw);
  }
  function measure() {
    const { top, bottom, height } = story.getBoundingClientRect();
    const focus = innerHeight * 0.5;
    const tail = Math.max(1, page.getBoundingClientRect().bottom - bottom - focus);
    target = bottom >= focus ? Math.max(-0.13, (focus - top) / height) : 1 + 0.6 * clamp((focus - bottom) / tail);
    if (current === undefined) {
      current = target;
      render(current);
    } else if (!frame && current !== target) {
      lastTime = performance.now();
      frame = requestAnimationFrame(draw);
    }
  }
  const resize = new ResizeObserver(measure);
  resize.observe(page);
  resize.observe(story);
  addEventListener('scroll', measure, { passive: true });
  addEventListener('resize', measure);
  measure();
  return () => {
    cancelAnimationFrame(frame);
    resize.disconnect();
    removeEventListener('scroll', measure);
    removeEventListener('resize', measure);
  };
}
