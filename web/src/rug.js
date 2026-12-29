// The rug: a waffle chart that happens to be woven.
//
// Every knot of the field is the same small slice of the token's supply, dyed by
// who holds it. The largest and most dangerous holders sit at the centre and the
// crowd fills the edges, so the stepped diamond of a kilim draws itself from the
// data. Pull a holder out and the hole they leave is exactly their share.

import gsap from 'gsap';

export const DYES = {
  creator: ['#eeb02e', '#d99a1c'],
  launch: ['#d8432f', '#b93424'],
  wallet: ['#b9774a', '#9c5f37'],
  program: ['#7fa05a', '#698849'],
  exchange: ['#a9a3b8', '#928ca3'],
  locked: ['#9d86e0', '#8570c9'],
  burned: ['#2c2320', '#3a2f2a'],
  pool: ['#3f8fc4', '#3279aa'],
  crowd: ['#efe6d0', '#e0d4b8']
};
const ORDER = Object.keys(DYES);
const RAW_WOOL = ['#d9cfb8', '#cdc2a8'];
const BORDER = 4;
const FRINGE = 1.6; // in knots

const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const noise = (x, y) => {
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
  return n - Math.floor(n);
};

/** Who holds the supply, sorted from the centre of the rug to its edge. */
export function threadsOf(analysis) {
  const { holders, launch } = analysis;
  const early = new Set(launch?.buyers);
  const threads = holders.map(h => ({
    owner: h.owner,
    share: h.share,
    label: h.label,
    role: h.owner === launch?.creator ? 'creator' : early.has(h.owner) ? 'launch' : h.kind
  }));
  threads.sort((a, b) => ORDER.indexOf(a.role) - ORDER.indexOf(b.role) || b.share - a.share);
  const known = threads.reduce((sum, t) => sum + t.share, 0);
  if (known < 1) threads.push({ owner: null, share: 1 - known, role: 'crowd', label: '' });
  return threads;
}

export class Rug {
  constructor(canvas, { cols = 88, rows = 64 } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.cols = cols;
    this.rows = rows;
    this.state = { woven: 0, dyed: 0, pulled: 0, focus: 0 };
    this.threads = [];
    this.pulledOwners = new Set();
    this.focusOwners = null;
    this.dirty = true;
    this.sprites = new Map();
    this.buildKnots();
    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(canvas);
    this.tick = () => this.dirty && this.draw();
    gsap.ticker.add(this.tick);
    this.resize();
  }

  destroy() {
    gsap.killTweensOf(this.state);
    gsap.ticker.remove(this.tick);
    this.observer.disconnect();
  }

  buildKnots() {
    const { cols, rows } = this;
    this.knots = [];
    this.field = [];
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const edge = Math.min(x, y, cols - 1 - x, rows - 1 - y);
        const knot = { x, y, edge, thread: -1, shade: noise(x, y), order: 0 };
        if (edge >= BORDER) {
          const u = Math.abs(x - (cols - 1) / 2) / (cols / 2 - BORDER);
          const v = Math.abs(y - (rows - 1) / 2) / (rows / 2 - BORDER);
          // Stepped diamond, with small teeth like the edge of a kilim motif.
          const teeth = (Math.abs((Math.abs(x - (cols - 1) / 2) % 8) - 4) / 4) * 0.05;
          knot.order = Math.round((u + v + teeth) * 34) + v * 0.5;
          this.field.push(knot);
        }
        this.knots.push(knot);
      }
    }
    this.field.sort((a, b) => a.order - b.order);
    this.share = 1 / this.field.length;
  }

  setThreads(threads) {
    this.threads = threads;
    let next = 0;
    let exact = 0;
    threads.forEach((thread, index) => {
      exact += thread.share * this.field.length;
      const end = index === threads.length - 1 ? this.field.length : Math.round(exact);
      for (; next < end && next < this.field.length; next++) this.field[next].thread = index;
    });
    for (; next < this.field.length; next++) this.field[next].thread = threads.length - 1;
    this.dirty = true;
  }

  /** How far the colour must spread to cover these roles, from 0 to 1. */
  reach(roles) {
    const last = this.field[this.field.length - 1].order * 1.02;
    const orders = this.field.filter(k => roles.includes(this.threads[k.thread]?.role)).map(k => k.order);
    return orders.length ? Math.max(...orders) / last : 0;
  }

  // --- Animation: every method returns a GSAP tween, so callers can chain them.

  to(vars) {
    return gsap.to(this.state, { ...vars, onUpdate: () => (this.dirty = true) });
  }

  set(state) {
    gsap.killTweensOf(this.state);
    Object.assign(this.state, state);
    this.dirty = true;
  }

  /** Weave up to a fraction of the width. */
  weave(amount, duration = 1.6) {
    return this.to({ woven: amount, duration, ease: 'none' });
  }

  /** Let the colour spread from the centre. */
  dye(duration = 1.6) {
    return this.to({ dyed: 1, duration, ease: 'power1.inOut' });
  }

  pull(owners, duration = 2.4) {
    this.pulledOwners = new Set(owners);
    this.state.pulled = 0;
    return this.to({ pulled: 1, duration, ease: 'power1.in' });
  }

  mend(duration = 0.9) {
    return this.to({ pulled: 0, duration, ease: 'power2.out' });
  }

  focus(owners) {
    if (owners?.length) this.focusOwners = new Set(owners);
    this.to({ focus: owners?.length ? 1 : 0, duration: 0.25, overwrite: 'auto' });
  }

  // --- Drawing

  resize() {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    if (!w || !h) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.size = Math.floor(
      Math.min(this.canvas.width / (this.cols + FRINGE * 2), this.canvas.height / this.rows)
    );
    this.left = Math.round((this.canvas.width - this.size * this.cols) / 2);
    this.top = Math.round((this.canvas.height - this.size * this.rows) / 2);
    // A knot is a whole number of pixels, so the rug rarely fills its canvas: tell the
    // text below where the fringe really starts.
    const edge = (this.left - this.size * FRINGE) / dpr;
    this.canvas.closest('.loom')?.style.setProperty('--rug-edge', `${Math.max(0, edge)}px`);
    this.sprites.clear();
    this.dirty = true;
  }

  sprite(color) {
    let sprite = this.sprites.get(color);
    if (sprite) return sprite;
    const s = this.size;
    sprite = document.createElement('canvas');
    sprite.width = sprite.height = s;
    const c = sprite.getContext('2d');
    // Two plies leaning on each other: the "V" of a knot seen from above.
    c.fillStyle = color;
    c.beginPath();
    c.moveTo(0, 0);
    c.lineTo(s / 2, s * 0.34);
    c.lineTo(s, 0);
    c.lineTo(s, s * 0.68);
    c.lineTo(s / 2, s);
    c.lineTo(0, s * 0.68);
    c.closePath();
    c.fill();
    c.fillStyle = 'rgba(0,0,0,0.16)';
    c.beginPath();
    c.moveTo(s / 2, s * 0.34);
    c.lineTo(s, 0);
    c.lineTo(s, s * 0.68);
    c.lineTo(s / 2, s);
    c.closePath();
    c.fill();
    this.sprites.set(color, sprite);
    return sprite;
  }

  colorOf(knot) {
    if (knot.edge < BORDER) return this.borderColor(knot);
    const alt = knot.shade > 0.72 ? 1 : 0;
    const reach = this.field[this.field.length - 1].order * 1.02;
    if (knot.thread < 0 || knot.order > this.state.dyed * reach) return RAW_WOOL[alt];
    const pair = DYES[this.threads[knot.thread].role] ?? DYES.crowd;
    // Neighbouring holders of the same kind swap shades, so each keeps an outline.
    return pair[(knot.thread + alt) % 2];
  }

  borderColor({ x, y, edge }) {
    if (edge === 0) return '#2c2320';
    if (edge === 3) return '#d8432f';
    const along = y < BORDER || y >= this.rows - BORDER ? x : y;
    const tooth = Math.abs((along % 6) - 3);
    return (edge === 1 ? tooth > 1 : tooth > 2) ? '#eeb02e' : '#24306f';
  }

  draw() {
    this.dirty = false;
    const { ctx, size: s, left, top, cols, rows, state } = this;
    if (!s) return;
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    const wovenKnots = state.woven * rows * cols;
    this.drawWarp(state.woven);

    for (const knot of this.knots) {
      const rank = knot.x * rows + (knot.x % 2 ? rows - 1 - knot.y : knot.y);
      if (rank > wovenKnots) continue;
      const thread = this.threads[knot.thread];
      let dx = 0;
      let dy = 0;
      let alpha = 1;
      if (state.pulled > 0 && thread?.owner && this.pulledOwners.has(thread.owner)) {
        // Threads run out from the side, row after row, then drop.
        const wait = (knot.y / rows) * 0.45 + (knot.x / cols) * 0.2 + knot.shade * 0.05;
        const p = clamp((state.pulled - wait) / 0.3);
        dx = p * p * s * (10 + knot.shade * 10);
        dy = p * p * p * s * (26 + knot.shade * 18);
        alpha = 1 - p;
        if (alpha <= 0) continue;
      }
      if (state.focus > 0 && knot.edge >= BORDER && !(thread && this.focusOwners?.has(thread.owner))) {
        alpha *= 1 - state.focus * 0.72;
      }
      ctx.globalAlpha = alpha;
      ctx.drawImage(this.sprite(this.colorOf(knot)), left + knot.x * s + dx, top + knot.y * s + dy);
    }
    ctx.globalAlpha = 1;
  }

  /** The bare threads of the loom: seen before weaving and through every hole. */
  drawWarp(woven) {
    const { ctx, size: s, left, top, cols, rows } = this;
    ctx.fillStyle = '#141c49';
    ctx.fillRect(left, top, cols * s, rows * s);
    ctx.fillStyle = 'rgba(239,230,208,0.2)';
    const line = Math.max(1, Math.round(s * 0.14));
    for (let y = 0; y < rows; y++) {
      const mid = top + y * s + Math.floor(s / 2);
      ctx.fillRect(left, mid, cols * s, line);
    }
    ctx.fillStyle = '#d9cfb8';
    for (let y = 0; y < rows; y++) {
      const mid = top + y * s + Math.floor(s / 2);
      const reach = s * FRINGE * (0.7 + noise(y, 3) * 0.3);
      if (woven > 0) ctx.fillRect(left - reach, mid, reach, line);
      if (woven >= 1) ctx.fillRect(left + cols * s, mid, s * FRINGE * (0.7 + noise(y, 7) * 0.3), line);
    }
  }

  /** The holder under the pointer, if any. */
  threadAt(clientX, clientY) {
    const box = this.canvas.getBoundingClientRect();
    const dpr = this.canvas.width / box.width;
    const x = Math.floor(((clientX - box.left) * dpr - this.left) / this.size);
    const y = Math.floor(((clientY - box.top) * dpr - this.top) / this.size);
    if (x < 0 || y < 0 || x >= this.cols || y >= this.rows) return null;
    return this.threads[this.knots[y * this.cols + x].thread] ?? null;
  }
}
