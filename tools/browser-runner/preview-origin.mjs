export function previewOrigin(port = '8080') {
  if (!/^[1-9][0-9]{0,4}$/.test(port) || Number(port) > 65535) {
    throw new Error('NO7_PREVIEW_PORT must be a loopback gateway port from 1 to 65535')
  }
  return `http://127.0.0.1:${port}`
}

export async function requireSyntheticPreview(origin) {
  const response = await fetch(`${origin}/api/v1/status`, {
    redirect: 'error', signal: AbortSignal.timeout(5000),
  })
  if (!response.ok || (await response.json()).environment !== 'synthetic-preview') {
    throw new Error('A synthetic No7 preview is required before running browser tests')
  }
}