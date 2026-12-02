"use client";

import { motion, useReducedMotion } from "framer-motion";
import { PEOPLE, type PersonId } from "@/lib/data";
import { BOUNCY } from "@/components/motion";

type AvatarProps = { id: PersonId; size?: number; ring?: string; online?: boolean; className?: string };

export function Avatar({ id, size = 28, ring = "ring-white", online, className = "" }: AvatarProps) {
  const p = PEOPLE[id];
  return (
    <span className={`relative inline-block shrink-0 ${className}`} style={{ width: size, height: size }}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={p.avatar}
        alt={p.name}
        width={size}
        height={size}
        className={`block h-full w-full rounded-full ring-2 ${ring}`}
        draggable={false}
      />
      {online ? (
        <span
          className="absolute -bottom-0.5 -right-0.5 rounded-full bg-mint-deep ring-2 ring-white"
          style={{ width: Math.max(8, size * 0.28), height: Math.max(8, size * 0.28) }}
        />
      ) : null}
    </span>
  );
}

type StackProps = { ids: PersonId[]; size?: number; max?: number; delay?: number; ring?: string; extra?: number };

/** Overlapping avatars that pop in one after another. */
export function AvatarStack({ ids, size = 26, max = 4, delay = -1, ring = "ring-white", extra = 0 }: StackProps) {
  const reduce = useReducedMotion();
  const shown = ids.slice(0, max);
  const more = ids.length - shown.length + extra;
  const animated = delay >= 0 && !reduce;
  return (
    <span className="flex items-center">
      {shown.map((id, i) => (
        <motion.span
          key={id}
          className="relative"
          style={{ marginLeft: i === 0 ? 0 : -size * 0.32, zIndex: shown.length - i }}
          initial={animated ? { scale: 0, y: 8 } : false}
          animate={{ scale: 1, y: 0 }}
          transition={{ ...BOUNCY, delay: animated ? delay + i * 0.07 : 0 }}
          whileHover={{ y: -4, zIndex: 20 }}
        >
          <Avatar id={id} size={size} ring={ring} />
        </motion.span>
      ))}
      {more > 0 ? (
        <motion.span
          className={`relative grid place-items-center rounded-full bg-ink font-display text-[10.5px] font-semibold text-white ring-2 ${ring} tabular`}
          style={{ width: size, height: size, marginLeft: -size * 0.32 }}
          initial={animated ? { scale: 0 } : false}
          animate={{ scale: 1 }}
          transition={{ ...BOUNCY, delay: animated ? delay + shown.length * 0.07 : 0 }}
        >
          +{more}
        </motion.span>
      ) : null}
    </span>
  );
}
