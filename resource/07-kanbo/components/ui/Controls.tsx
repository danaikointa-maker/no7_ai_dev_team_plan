"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useId, type ReactNode } from "react";
import { BOUNCY, JELLY } from "@/components/motion";
import { TAG_TONE, TONE, type Tag } from "@/lib/data";

/** Segmented control with a springy white pill that squashes as it slides. */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  counts,
  size = "md",
  label,
}: {
  options: readonly T[];
  value: T;
  onChange: (v: T) => void;
  counts?: Partial<Record<T, number>>;
  size?: "sm" | "md";
  label: string;
}) {
  const id = useId();
  const reduce = useReducedMotion();
  return (
    <div role="radiogroup" aria-label={label} className="flex items-center gap-0.5 rounded-2xl bg-ink/[0.055] p-1">
      {options.map((o) => {
        const active = o === value;
        return (
          <button
            key={o}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o)}
            className={`relative flex items-center gap-1.5 rounded-xl font-semibold transition-colors ${
              size === "sm" ? "h-7 px-2.5 text-[12px]" : "h-8 px-3 text-[12.5px]"
            } ${active ? "text-ink" : "text-ink-3 hover:text-ink-2"}`}
          >
            {active ? (
              <motion.span
                layoutId={`seg-${id}`}
                className="absolute inset-0 rounded-xl bg-white shadow-[0_1px_0_rgba(35,33,43,.05),0_4px_12px_-4px_rgba(35,33,43,.18)]"
                transition={reduce ? { duration: 0 } : JELLY}
              />
            ) : null}
            <span className="relative">{o}</span>
            {counts && counts[o] !== undefined ? (
              <span className={`relative tabular text-[11px] ${active ? "text-ink-2" : "text-ink-3"}`}>{counts[o]}</span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}

/** Chunky toggle switch with a squashy knob. */
export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  const reduce = useReducedMotion();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex items-center gap-2 rounded-xl px-1.5 py-1 text-[12.5px] font-semibold text-ink-2 hover:text-ink"
    >
      <span className={`relative flex h-[22px] w-[38px] items-center rounded-full p-[3px] transition-colors ${checked ? "bg-ink" : "bg-ink/15"}`}>
        <motion.span
          layout
          transition={reduce ? { duration: 0 } : BOUNCY}
          whileTap={{ scaleX: 1.35 }}
          className={`block h-4 w-4 rounded-full ${checked ? "ml-auto bg-butter" : "bg-white"}`}
        />
      </span>
      {label}
    </button>
  );
}

export function TagChip({ tag }: { tag: Tag }) {
  return (
    <span className={`inline-flex h-[21px] items-center rounded-full px-2 text-[11px] font-semibold ${TONE[TAG_TONE[tag]].chip}`}>
      {tag}
    </span>
  );
}

/** Primary chunky ink button (squashes on press). */
export function InkButton({ children, onClick, label }: { children: ReactNode; onClick?: () => void; label?: string }) {
  return (
    <motion.button
      type="button"
      aria-label={label}
      onClick={onClick}
      whileHover={{ y: -1.5, scale: 1.02 }}
      whileTap={{ scaleX: 1.06, scaleY: 0.9 }}
      transition={BOUNCY}
      className="flex h-9 items-center gap-1.5 rounded-[14px] bg-ink px-3.5 text-[13px] font-semibold text-white shadow-[0_6px_14px_-6px_rgba(35,33,43,.55),inset_0_1px_0_rgba(255,255,255,.12)]"
    >
      {children}
    </motion.button>
  );
}

export function GhostButton({ children, onClick, label }: { children: ReactNode; onClick?: () => void; label?: string }) {
  return (
    <motion.button
      type="button"
      aria-label={label}
      onClick={onClick}
      whileTap={{ scale: 0.95 }}
      transition={BOUNCY}
      className="flex h-9 items-center gap-1.5 rounded-[14px] border border-line-strong bg-white px-3 text-[13px] font-semibold text-ink-2 hover:text-ink"
    >
      {children}
    </motion.button>
  );
}
