"use client";

import { useReducedMotion } from "framer-motion";
import { useEffect, useRef } from "react";

export type OrbMode = "idle" | "thinking" | "done";

const N = 560;
const GOLDEN = Math.PI * (3 - Math.sqrt(5));
// pastel-deep stops the particles travel through (lilac → peach → sky → mint)
const STOPS: [number, number, number][] = [
  [138, 104, 238],
  [240, 139, 94],
  [79, 143, 234],
  [47, 154, 99],
  [138, 104, 238],
];

function mix(t: number): [number, number, number] {
  const x = ((t % 1) + 1) % 1;
  const seg = x * (STOPS.length - 1);
  const i = Math.floor(seg);
  const f = seg - i;
  const a = STOPS[i];
  const b = STOPS[Math.min(i + 1, STOPS.length - 1)];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
}

/**
 * The Kanbo copilot orb — a glowing pastel core wrapped in a rotating particle sphere.
 * Canvas 2D with a hand-rolled 3D projection. Particles assemble from a scattered cloud on mount,
 * swirl and ripple while "thinking", and send out a soft ring wave when the plan is ready.
 * One canvas, one rAF loop, paused when off-screen or when the tab is hidden.
 */
export function CopilotOrb({ size = 200, mode = "idle" }: { size?: number; mode?: OrbMode }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const modeRef = useRef<OrbMode>(mode);
  const waveAt = useRef(-1);
  const reduce = useReducedMotion();

  useEffect(() => {
    if (mode === "done" && modeRef.current !== "done") waveAt.current = performance.now();
    modeRef.current = mode;
  }, [mode]);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    // sphere points (Fibonacci) + a scattered start position for the assemble effect
    const pts = Array.from({ length: N }, (_, i) => {
      const y = 1 - (i / (N - 1)) * 2;
      const r = Math.sqrt(1 - y * y);
      const phi = i * GOLDEN;
      const sx = Math.cos(phi) * r;
      const sz = Math.sin(phi) * r;
      const k = 1.8 + Math.random() * 2.4;
      const a = Math.random() * Math.PI * 2;
      const b = Math.acos(Math.random() * 2 - 1);
      return {
        x: sx,
        y,
        z: sz,
        lat: Math.asin(y),
        sx: Math.cos(a) * Math.sin(b) * k,
        sy: Math.cos(b) * k,
        sz: Math.sin(a) * Math.sin(b) * k,
        hue: (Math.atan2(sz, sx) / (Math.PI * 2) + 0.5) * 0.75 + (y + 1) * 0.12,
        delay: Math.random() * 0.35,
      };
    });

    const cx = size / 2;
    const cy = size / 2;
    const R = size * 0.355;
    const start = performance.now();
    let raf = 0;
    let visible = true;
    let spin = 0;
    let speed = 0.25;
    let energy = 0; // 0 calm → 1 thinking
    let last = start;

    function frame(now: number) {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const m = modeRef.current;
      const targetSpeed = m === "thinking" ? 1.6 : m === "done" ? 0.45 : 0.3;
      speed += (targetSpeed - speed) * Math.min(1, dt * 3);
      energy += ((m === "thinking" ? 1 : 0) - energy) * Math.min(1, dt * 2.5);
      spin += speed * dt;
      const t = (now - start) / 1000;
      const assemble = reduce ? 1 : Math.min(1, t / 1.5);

      ctx!.clearRect(0, 0, size, size);

      // soft halo
      const halo = ctx!.createRadialGradient(cx, cy, R * 0.2, cx, cy, size * 0.5);
      halo.addColorStop(0, `rgba(226,217,255,${0.75 + energy * 0.2})`);
      halo.addColorStop(0.45, `rgba(255,214,194,${0.28 + energy * 0.15})`);
      halo.addColorStop(1, "rgba(255,255,255,0)");
      ctx!.fillStyle = halo;
      ctx!.fillRect(0, 0, size, size);

      // glowing gradient core (clay-glass sphere with an offset highlight)
      const pulse = 1 + Math.sin(t * (2 + energy * 4)) * (0.015 + energy * 0.035);
      const coreR = R * 0.78 * pulse * (0.4 + 0.6 * easeOut(assemble));
      const hx = cx - coreR * 0.35;
      const hy = cy - coreR * 0.4;
      const core = ctx!.createRadialGradient(hx, hy, coreR * 0.05, cx, cy, coreR);
      core.addColorStop(0, "rgba(255,255,255,0.95)");
      core.addColorStop(0.35, "rgba(255,214,194,0.9)");
      core.addColorStop(0.7, "rgba(184,160,255,0.85)");
      core.addColorStop(1, "rgba(130,170,255,0.55)");
      ctx!.beginPath();
      ctx!.arc(cx, cy, Math.max(0.5, coreR), 0, Math.PI * 2);
      ctx!.fillStyle = core;
      ctx!.fill();

      // ring wave when a plan lands
      if (waveAt.current > 0) {
        const w = (now - waveAt.current) / 1000;
        if (w < 1.4) {
          for (let k = 0; k < 2; k++) {
            const p = Math.max(0, w - k * 0.18) / 1.2;
            if (p <= 0 || p >= 1) continue;
            ctx!.beginPath();
            ctx!.arc(cx, cy, R * (0.9 + p * 0.75), 0, Math.PI * 2);
            ctx!.strokeStyle = `rgba(138,104,238,${(1 - p) * 0.45})`;
            ctx!.lineWidth = 2.5 * (1 - p) + 0.5;
            ctx!.stroke();
          }
        } else waveAt.current = -1;
      }

      // particles
      const ay = spin;
      const ax = 0.42 + Math.sin(t * 0.35) * 0.12;
      const cosY = Math.cos(ay);
      const sinY = Math.sin(ay);
      const cosX = Math.cos(ax);
      const sinX = Math.sin(ax);
      const f = 3.2;
      for (let i = 0; i < N; i++) {
        const p = pts[i];
        const a = easeOut(Math.max(0, Math.min(1, (assemble - p.delay) / (1 - p.delay))));
        const wob = 1 + Math.sin(p.lat * 5 + t * 3.2) * (0.012 + energy * 0.07) + Math.sin(p.hue * 18 + t * 2) * energy * 0.03;
        let x = (p.sx + (p.x - p.sx) * a) * wob;
        let y = (p.sy + (p.y - p.sy) * a) * wob;
        let z = (p.sz + (p.z - p.sz) * a) * wob;
        // rotate Y
        const x1 = x * cosY + z * sinY;
        const z1 = -x * sinY + z * cosY;
        // rotate X
        const y1 = y * cosX - z1 * sinX;
        const z2 = y * sinX + z1 * cosX;
        x = x1;
        y = y1;
        z = z2;
        const s = f / (f - Math.min(z, 2.2));
        const px = cx + x * R * s;
        const py = cy + y * R * s;
        const depth = Math.max(0, Math.min(1, (z + 1) / 2)); // 0 back → 1 front
        const [r, g, b] = mix(p.hue + t * 0.03);
        const alpha = (0.18 + depth * 0.8) * (0.35 + 0.65 * a);
        const rad = (0.55 + depth * 1.35) * (1 + energy * 0.25);
        ctx!.beginPath();
        ctx!.arc(px, py, Math.max(0.2, rad), 0, Math.PI * 2);
        ctx!.fillStyle = `rgba(${r | 0},${g | 0},${b | 0},${alpha.toFixed(3)})`;
        ctx!.fill();
      }

      if (!reduce && visible) raf = requestAnimationFrame(frame);
    }

    raf = requestAnimationFrame(frame);

    const io = new IntersectionObserver(([e]) => {
      const was = visible;
      visible = e.isIntersecting && document.visibilityState === "visible";
      if (visible && !was && !reduce) {
        last = performance.now();
        cancelAnimationFrame(raf);
        raf = requestAnimationFrame(frame);
      }
    });
    io.observe(canvas);
    const onVis = () => {
      const was = visible;
      visible = document.visibilityState === "visible";
      if (visible && !was && !reduce) {
        last = performance.now();
        cancelAnimationFrame(raf);
        raf = requestAnimationFrame(frame);
      }
    };
    document.addEventListener("visibilitychange", onVis);
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [size, reduce]);

  return <canvas ref={ref} style={{ width: size, height: size }} className="block" aria-hidden="true" />;
}

function easeOut(x: number) {
  return 1 - Math.pow(1 - x, 3);
}
