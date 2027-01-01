// Finds the files named in a reply and turns them into links.
const MOST = 30

// Fenced code stays as it is. Then: `inline code`, [a link](to/a/file), a bare /path or ~/path
const FENCE = /^( {0,3})(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:^ {0,3}\2[`~]*[ \t]*$|$(?![\s\S]))/gm
const NAMED = /(`+)([^`\n]+)\1(?!`)|\[([^\]\n]*)\]\(<?((?:file:\/\/|~?\/)[^)>\n]+)>?\)|\[[^\]\n]*\]\([^)\n]*\)|<?https?:\/\/[^\s>]+|(?<![\w/.~:])(~?\/[\w.@+\-/]*[\w/])/g

export type Found = { start: number; end: number; label: string; path: string }

function real(written: string, home: string, folder: string): string | undefined {
  let path = written.trim().replace(/:\d+(?:[:-]\d+)?$/, '') // file.ts:12 -> file.ts
  if (path.startsWith('file://')) {
    try { path = decodeURIComponent(path.slice(7)) } catch { return undefined }
  }
  if (path.startsWith('~/')) return home + path.slice(1)
  if (path.startsWith('/')) return path.length > 1 && !path.startsWith('//') ? path : undefined
  return folder && /^[^\s/][^\n]*(?:\/|\.\w+$)/.test(path) && !/[|<>*$"'=(){};]/.test(path) ? `${folder}/${path}` : undefined
}

export function find(text: string, home: string, folder: string): Found[] {
  const fences = [...text.matchAll(FENCE)].map(m => [m.index, m.index + m[0].length] as const)
  const found: Found[] = []
  for (const m of text.matchAll(NAMED)) {
    const start = m.index, end = start + m[0].length
    if (found.length >= MOST) break
    if (fences.some(([a, b]) => start < b && end > a)) continue
    const written = m[2] ?? m[4] ?? m[5]
    if (written === undefined) continue
    const path = real(written, home, m[2] ? folder : '')
    if (path) found.push({ start, end, label: m[2] ? m[2].trim() : m[4] ? m[3] || m[4] : written, path })
  }
  return found
}

export const address = (path: string) => 'file://' + path.split('/').map(encodeURIComponent).join('/').replace(/[()]/g, c => (c === '(' ? '%28' : '%29'))

export function link(text: string, found: readonly Found[]): string {
  let out = '', at = 0
  for (const f of found) {
    out += text.slice(at, f.start) + `[${f.label.replace(/[\\[\]*_`]/g, '\\$&')}](${address(f.path)})`
    at = f.end
  }
  return out + text.slice(at)
}

export const kindOf = (path: string) =>
  /\.(mp3|wav|ogg|oga|opus|flac|m4a|aac)$/i.test(path) ? 'sound' as const
    : /\.(png|jpe?g|gif|webp|avif|heic|bmp|svg)$/i.test(path) ? 'picture' as const : undefined
