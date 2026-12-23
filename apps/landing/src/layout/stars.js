export const specks = Array.from({ length: 45 }, (_, i) => ({
  left: `${(i * 79.73 + 11) % 100}%`,
  top: `${(i * 47.34 + 7) % 85}%`,
  animationDelay: `${-i * 0.72}s`,
}));
