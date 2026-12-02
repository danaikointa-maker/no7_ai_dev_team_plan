"use client";

import { motion, useReducedMotion } from "framer-motion";
import { BOUNCY } from "@/components/motion";
import { PEOPLE, type PersonId } from "@/lib/data";

export type OrbitPerson = { who: PersonId; hours: number; capacity: number };

const TILT = 62; // plane tilt in degrees (must match the orbit-face keyframes)
const PLANE = 300;
const RINGS = [
  { r: 64, spin: 26, label: "At capacity" },
  { r: 104, spin: 42, label: "Busy" },
  { r: 142, spin: 64, label: "Has room" },
];

function ringOf(load: number) {
  return load >= 0.95 ? 0 : load >= 0.75 ? 1 : 2;
}

/**
 * Team orbit — people circle the sprint core on a tilted CSS-3D plane.
 * Ring = load band, bubble size = booked hours. Avatars billboard (always face the camera)
 * by counter-rotating against their ring. Hover the stage to pause the orbit.
 */
export function TeamOrbit({ people, booked }: { people: OrbitPerson[]; booked: number }) {
  const reduce = useReducedMotion();
  const byRing = RINGS.map((_, i) => people.filter((p) => ringOf(p.hours / p.capacity) === i));

  return (
    <div className="group relative h-[214px] select-none" style={{ perspective: 900 }}>
      {/* floor glow (2D, behind the 3D plane) */}
      <div aria-hidden="true" className="absolute left-1/2 top-[60%] h-[150px] w-[320px] -translate-x-1/2 -translate-y-1/2 rounded-[50%]" style={{ background: "radial-gradient(closest-side, rgba(226,217,255,.9), rgba(226,217,255,0))" }} />
      {/* core — a 2D billboard drawn beneath the 3D plane (Chrome mis-sorts layers that touch the plane) */}
      <motion.div
        className="absolute left-1/2 top-[60%] w-max -translate-x-1/2 -translate-y-[88%]"
        initial={reduce ? false : { scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ ...BOUNCY, delay: 0.2 }}
      >
        <div className="relative grid h-[66px] w-[66px] place-items-center">
          <span className="absolute -inset-5 rounded-full" style={{ background: "radial-gradient(closest-side, rgba(255,214,194,.8), rgba(255,214,194,0))" }} />
          <span
            className="absolute inset-0 animate-breathe rounded-full"
            style={{ background: "radial-gradient(circle at 34% 30%, #fff 0%, #FFD6C2 30%, #B8A0FF 66%, #82AAFF 100%)", boxShadow: "inset 0 -6px 12px rgba(90,60,194,.25), 0 10px 20px -8px rgba(90,60,194,.55)", animationDuration: "3.2s" }}
          />
          <span className="relative text-center leading-none">
            <span className="block font-display text-[17px] font-bold text-ink tabular">{booked}%</span>
            <span className="block text-[8.5px] font-bold uppercase tracking-[0.1em] text-ink/70">booked</span>
          </span>
        </div>
      </motion.div>
      <div
        className="absolute left-1/2 top-[60%]"
        style={{ width: PLANE, height: PLANE, marginLeft: -PLANE / 2, marginTop: -PLANE / 2, transform: `rotateX(${TILT}deg)`, transformStyle: "preserve-3d" }}
      >
        {/* rings */}
        {RINGS.map((ring, i) => (
          <motion.div
            key={ring.r}
            className={`absolute rounded-full border-2 ${i === 0 ? "border-rose-deep/35" : i === 1 ? "border-sky-deep/35" : "border-dashed border-mint-deep/40"}`}
            style={{ left: PLANE / 2 - ring.r, top: PLANE / 2 - ring.r, width: ring.r * 2, height: ring.r * 2 }}
            initial={reduce ? false : { scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ ...BOUNCY, delay: 0.25 + i * 0.1 }}
          />
        ))}

        {/* orbiting people */}
        {RINGS.map((ring, i) => (
          <div
            key={`spin-${ring.r}`}
            className="absolute inset-0 animate-[orbit-spin_linear_infinite] group-hover:[animation-play-state:paused]"
            style={{ animationDuration: `${ring.spin}s`, transformStyle: "preserve-3d" }}
          >
            {byRing[i].map((p, k) => {
              const a = (k / Math.max(1, byRing[i].length)) * Math.PI * 2 + i * 0.9;
              const x = PLANE / 2 + Math.cos(a) * ring.r;
              const y = PLANE / 2 + Math.sin(a) * ring.r;
              const size = Math.round(24 + (p.hours / 44) * 14);
              const load = p.hours / p.capacity;
              const tone = load >= 0.95 ? "#E0466E" : load >= 0.75 ? "#4F8FEA" : "#2F9A63";
              return (
                <motion.div
                  key={p.who}
                  className="absolute h-0 w-0"
                  style={{ transformStyle: "preserve-3d" }}
                  initial={reduce ? false : { left: PLANE / 2, top: PLANE / 2 }}
                  animate={{ left: x, top: y }}
                  transition={{ type: "spring", stiffness: 120, damping: 15, delay: 0.45 + (i * 3 + k) * 0.06 }}
                >
                  <div
                    className="absolute left-0 top-0 h-0 w-0 animate-[orbit-face_linear_infinite] group-hover:[animation-play-state:paused]"
                    style={{ animationDuration: `${ring.spin}s`, transform: `rotateX(-${TILT}deg)`, transformStyle: "preserve-3d" }}
                  >
                    <motion.div
                      className="absolute flex w-max -translate-x-1/2 -translate-y-full flex-col items-center"
                      initial={reduce ? false : { scale: 0 }}
                      animate={{ scale: 1 }}
                      whileHover={{ scale: 1.15, y: -4 }}
                      transition={{ ...BOUNCY, delay: 0.5 + (i * 3 + k) * 0.06 }}
                      title={`${PEOPLE[p.who].name} · ${p.hours}/${p.capacity}h`}
                    >
                      <span
                        className="block rounded-full p-[3px] shadow-[0_8px_14px_-8px_rgba(35,33,43,.55)]"
                        style={{ background: `conic-gradient(${tone} ${Math.min(1, load) * 360}deg, rgba(35,33,43,.12) 0)` }}
                      >
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={PEOPLE[p.who].avatar} alt={PEOPLE[p.who].name} width={size} height={size} className="block max-w-none rounded-full ring-2 ring-white" style={{ width: size, height: size }} draggable={false} />
                      </span>
                      <span className="mt-0.5 rounded-full bg-white px-1.5 text-[10px] font-bold text-ink shadow-[0_2px_6px_-3px_rgba(35,33,43,.4)] tabular">{p.hours}h</span>
                    </motion.div>
                  </div>
                </motion.div>
              );
            })}
          </div>
        ))}

      </div>
    </div>
  );
}

export const ORBIT_LEGEND = [
  { label: "At capacity", cls: "bg-rose-deep" },
  { label: "Busy", cls: "bg-sky-deep" },
  { label: "Has room", cls: "bg-mint-deep" },
];
