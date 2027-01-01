export type MotionMode = 'full' | 'balanced' | 'reduced' | 'off'

export function readMotionMode(value: unknown): MotionMode {
  return value === 'full' || value === 'balanced' || value === 'reduced' || value === 'off'
    ? value : 'balanced'
}

export function effectiveMotionMode(mode: MotionMode, systemReduced: boolean): MotionMode {
  return systemReduced && (mode === 'full' || mode === 'balanced') ? 'reduced' : mode
}

export function motionStatus(mode: MotionMode, systemReduced: boolean): 'system-reduced' | 'saved-off' | null {
  if (!systemReduced) return null
  return mode === 'off' ? 'saved-off' : 'system-reduced'
}

export function motionDuration(mode: MotionMode, systemReduced: boolean): number {
  if (systemReduced) return 0
  const effective = effectiveMotionMode(mode, systemReduced)
  return effective === 'full' ? 220 : effective === 'balanced' ? 140 : effective === 'reduced' ? 60 : 0
}