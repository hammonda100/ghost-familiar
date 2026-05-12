// ── Base renderer class ──────────────────────────────────
class Renderer {
  constructor(canvas, params) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.params = params;
    this.width = canvas.width;
    this.height = canvas.height;
    this.time = 0;
    this.activity = 0;
  }
  update(activity) { this.activity = activity; }
  render() { this.time += 0.016; }
  destroy() {}
  clear() {
    const cs = getComputedStyle(this.canvas);
    const dark = cs.backgroundColor?.includes('111') || cs.backgroundColor === 'rgba(0, 0, 0, 0)';
    this.ctx.fillStyle = dark ? '#111' : '#f5f5f5';
    this.ctx.fillRect(0, 0, this.width, this.height);
  }
}

// ── 1. BreathingGlyph ────────────────────────────────────
class BreathingGlyph extends Renderer {
  render() {
    super.render();
    this.clear();
    const cx = this.width / 2, cy = this.height / 2;
    const breath = Math.sin(this.time * 0.8 * this.params.speed) * 0.15 + 0.85;
    const r = 60 * breath * this.params.density;

    // Outer
    this.ctx.beginPath();
    this.ctx.arc(cx, cy, r, 0, Math.PI * 2);
    this.ctx.strokeStyle = this.params.color_temperature > 0.5 ? '#6c63ff' : '#4fc3f7';
    this.ctx.lineWidth = 2;
    this.ctx.stroke();

    // Inner
    const ir = r * 0.5 * (Math.sin(this.time * 1.2) * 0.3 + 0.7);
    this.ctx.beginPath();
    this.ctx.arc(cx, cy, ir, 0, Math.PI * 2);
    this.ctx.fillStyle = this.params.color_temperature > 0.5 ? 'rgba(108,99,255,0.15)' : 'rgba(79,195,247,0.15)';
    this.ctx.fill();

    // Pulse on activity
    if (this.activity > 0.5) {
      const pr = r + Math.sin(this.time * 8) * 5 * this.activity;
      this.ctx.beginPath();
      this.ctx.arc(cx, cy, pr, 0, Math.PI * 2);
      this.ctx.strokeStyle = 'rgba(108,99,255,0.2)';
      this.ctx.lineWidth = 1;
      this.ctx.stroke();
    }
  }
}

// ── 2. ParticleField ─────────────────────────────────────
class ParticleField extends Renderer {
  constructor(canvas, params) {
    super(canvas, params);
    this.count = Math.floor(40 * this.params.density);
    this.particles = Array.from({ length: this.count }, () => ({
      x: Math.random() * this.width, y: Math.random() * this.height,
      vx: (Math.random() - 0.5) * 0.8, vy: (Math.random() - 0.5) * 0.8,
      r: 2 + Math.random() * 3,
    }));
  }
  render() {
    super.render();
    this.clear();
    const connectDist = 100;
    const col = this.params.color_temperature > 0.5 ? [108, 99, 255] : [79, 195, 247];

    for (let i = 0; i < this.particles.length; i++) {
      const p = this.particles[i];
      // Drift
      p.x += p.vx * this.params.speed;
      p.y += p.vy * this.params.speed;
      if (p.x < 0 || p.x > this.width) p.vx *= -1;
      if (p.y < 0 || p.y > this.height) p.vy *= -1;

      // Activity jitter
      if (this.activity > 0.3) {
        p.x += (Math.random() - 0.5) * this.activity * 2;
        p.y += (Math.random() - 0.5) * this.activity * 2;
      }

      // Draw
      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},0.6)`;
      this.ctx.fill();

      // Connections
      for (let j = i + 1; j < this.particles.length; j++) {
        const q = this.particles[j];
        const dx = p.x - q.x, dy = p.y - q.y;
        const d = Math.sqrt(dx * dx + dy * dy);
        if (d < connectDist) {
          this.ctx.beginPath();
          this.ctx.moveTo(p.x, p.y);
          this.ctx.lineTo(q.x, q.y);
          this.ctx.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},${(1 - d / connectDist) * 0.3})`;
          this.ctx.lineWidth = 0.5;
          this.ctx.stroke();
        }
      }
    }
  }
}

// ── 3. FlowField ─────────────────────────────────────────
class FlowField extends Renderer {
  render() {
    super.render();
    this.clear();
    const layers = 5;
    const col = this.params.color_temperature > 0.5 ? [108, 99, 255] : [79, 195, 247];
    for (let l = 0; l < layers; l++) {
      const y0 = (this.height / (layers - 1)) * l;
      const offset = l * 0.5 + this.time * 0.3 * this.params.speed;
      this.ctx.beginPath();
      this.ctx.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},${0.2 + 0.15 * Math.sin(l)})`;
      this.ctx.lineWidth = 1.5;
      for (let x = 0; x < this.width; x += 2) {
        const y = y0 + Math.sin(x * 0.01 + offset) * 20 * this.params.density + Math.sin(x * 0.005 + offset * 0.7) * 10;
        if (x === 0) this.ctx.moveTo(x, y);
        else this.ctx.lineTo(x, y);
      }
      this.ctx.stroke();
    }
  }
}

// ── 4. TopologyGraph ─────────────────────────────────────
class TopologyGraph extends Renderer {
  constructor(canvas, params) {
    super(canvas, params);
    this.nodes = 8;
    this.nodePos = Array.from({ length: this.nodes }, () => ({
      x: 50 + Math.random() * (this.width - 100), y: 50 + Math.random() * (this.height - 100),
      r: 4 + Math.random() * 6,
    }));
    this.edges = [];
    for (let i = 0; i < this.nodes; i++)
      for (let j = i + 1; j < this.nodes; j++)
        this.edges.push([i, j]);
  }
  render() {
    super.render();
    this.clear();
    const col = this.params.color_temperature > 0.5 ? [108, 99, 255] : [79, 195, 247];
    // Edges
    this.edges.forEach(([i, j]) => {
      const a = this.nodePos[i], b = this.nodePos[j];
      this.ctx.beginPath();
      this.ctx.moveTo(a.x, a.y);
      this.ctx.lineTo(b.x, b.y);
      this.ctx.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},0.2)`;
      this.ctx.lineWidth = 0.5;
      this.ctx.stroke();
    });
    // Nodes
    const breath = Math.sin(this.time * 1.5 * this.params.speed) * 0.3 + 0.7;
    this.nodePos.forEach((n, i) => {
      const r = n.r * breath;
      this.ctx.beginPath();
      this.ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},0.6)`;
      this.ctx.fill();
    });
    // Activity pulse
    if (this.activity > 0.5) {
      this.nodePos.forEach(n => {
        this.ctx.beginPath();
        this.ctx.arc(n.x, n.y, n.r * 2, 0, Math.PI * 2);
        this.ctx.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},${this.activity * 0.3})`;
        this.ctx.lineWidth = 1;
        this.ctx.stroke();
      });
    }
  }
}

// ── 5. TypographicOrbit ──────────────────────────────────
class TypographicOrbit extends Renderer {
  constructor(canvas, params) {
    super(canvas, params);
    this.symbols = ['✦', '◆', '●', '◇', '◎', '△', '□', '◯', '⬡', '⚬'];
    this.orbits = 4;
    this.symbolIndices = Array.from({ length: this.orbits }, () => Math.floor(Math.random() * this.symbols.length));
  }
  render() {
    super.render();
    this.clear();
    const cx = this.width / 2, cy = this.height / 2;
    const col = this.params.color_temperature > 0.5 ? '#6c63ff' : '#4fc3f7';
    for (let o = 0; o < this.orbits; o++) {
      const orbitR = 30 + o * 40 * this.params.density;
      const speed = (0.3 + o * 0.2) * this.params.speed;
      const angle = this.time * speed + o * Math.PI / 2;
      const x = cx + Math.cos(angle) * orbitR;
      const y = cy + Math.sin(angle * 0.7) * orbitR * 0.7;
      this.ctx.font = `${12 + o * 3}px sans-serif`;
      this.ctx.fillStyle = col;
      this.ctx.textAlign = 'center';
      this.ctx.fillText(this.symbols[this.symbolIndices[o]], x, y);
    }
  }
}

// ── 6. WeatherField ──────────────────────────────────────
class WeatherField extends Renderer {
  constructor(canvas, params) {
    super(canvas, params);
    this.dots = 200;
    this.positions = Array.from({ length: this.dots }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      baseAlpha: 0.1 + Math.random() * 0.4,
      noiseOffset: Math.random() * 1000,
    }));
  }
  render() {
    super.render();
    this.clear();
    const col = this.params.color_temperature > 0.5 ? [108, 99, 255] : [79, 195, 247];
    this.positions.forEach(p => {
      const noise = Math.sin(p.noiseOffset + this.time * 0.5) * 0.3 + 0.5;
      const alpha = p.baseAlpha * (0.3 + noise * 0.7) * this.params.density;
      this.ctx.beginPath();
      const r = 2 + noise * 3;
      this.ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},${alpha})`;
      this.ctx.fill();
    });
  }
}

// ── 7. CellularGrowth ────────────────────────────────────
class CellularGrowth extends Renderer {
  constructor(canvas, params) {
    super(canvas, params);
    this.cells = Array.from({ length: 15 }, () => ({
      x: canvas.width / 2 + (Math.random() - 0.5) * 100,
      y: canvas.height / 2 + (Math.random() - 0.5) * 100,
      r: 5 + Math.random() * 20,
      growSpeed: 0.1 + Math.random() * 0.3,
      maxR: 40 + Math.random() * 60,
    }));
  }
  render() {
    super.render();
    this.clear();
    const col = this.params.color_temperature > 0.5 ? [108, 99, 255] : [79, 195, 247];
    this.cells.forEach(c => {
      c.r += c.growSpeed * this.params.speed;
      if (c.r > c.maxR) { c.r = 5; c.x = this.width / 2 + (Math.random() - 0.5) * 100; c.y = this.height / 2 + (Math.random() - 0.5) * 100; }
      this.ctx.beginPath();
      this.ctx.arc(c.x, c.y, c.r, 0, Math.PI * 2);
      this.ctx.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},0.3)`;
      this.ctx.lineWidth = 1;
      this.ctx.stroke();
      this.ctx.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},0.05)`;
      this.ctx.fill();
    });
  }
}

// ── 8. Oscilloscope ─────────────────────────────────────
class Oscilloscope extends Renderer {
  render() {
    super.render();
    this.clear();
    const col = this.params.color_temperature > 0.5 ? [108, 99, 255] : [79, 195, 247];
    const y0 = this.height / 2;
    const amplitude = 40 * this.params.density;
    const speed = this.params.speed;

    for (let ch = 0; ch < 2; ch++) {
      this.ctx.beginPath();
      const offset = ch * Math.PI;
      for (let x = 0; x < this.width; x++) {
        const t = x * 0.01 + this.time * speed * 0.5;
        const y = y0 + Math.sin(t + offset) * amplitude * Math.sin(t * 0.3) + Math.sin(t * 2.7 + offset) * amplitude * 0.3;
        if (x === 0) this.ctx.moveTo(x, y);
        else this.ctx.lineTo(x, y);
      }
      this.ctx.strokeStyle = ch === 0 ? `rgba(${col[0]},${col[1]},${col[2]},0.8)` : `rgba(${col[0]},${col[1]},${col[2]},0.3)`;
      this.ctx.lineWidth = ch === 0 ? 2 : 1;
      this.ctx.stroke();
    }
  }
}

// ── Registry ─────────────────────────────────────────────
const RENDERERS = {
  breathing_glyph: BreathingGlyph,
  particle_field: ParticleField,
  flow_field: FlowField,
  topology_graph: TopologyGraph,
  typographic_orbit: TypographicOrbit,
  weather_field: WeatherField,
  cellular_growth: CellularGrowth,
  oscilloscope: Oscilloscope,
};

// ── Init ─────────────────────────────────────────────────
let renderer = null;
let ws = null;

export function initPresence() {
  const canvas = document.getElementById('presence-canvas');

  // Fetch identity to choose renderer
  fetch('/api/identity')
    .then(r => r.json())
    .then(identity => {
      const Form = RENDERERS[identity.visual_form] || BreathingGlyph;
      renderer = new Form(canvas, identity.visual_params);

      // Animate
      function frame() {
        renderer.render();
        requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);

      // WebSocket for activity
      ws = new WebSocket(`ws://${location.host}/ws`);
      ws.onmessage = (e) => {
        const data = JSON.parse(e.data);
        if (data.type === 'presence' && renderer) {
          renderer.update(Math.random());
        }
      };
    });
}