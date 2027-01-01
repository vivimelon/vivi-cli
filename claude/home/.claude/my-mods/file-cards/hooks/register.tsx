import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'
import type { Playing } from '../types'
import { find, kindOf, link } from './paths'

// Files named in a reply become links, and one plain click opens any link (Claude Code itself wants Ctrl held); sounds also get a player, pictures are shown. ~/.claude/scripts/file-card.py
// measures a sound or makes the small copy of a picture, once per file.
const MOST_CARDS = 6
const ROWS = 12 // tallest picture
const TALL = 2.1 // a letter is about this much taller than wide
const ASH = '#8A7E88', BONE = '#D9CFC1'

type Card = { kind: 'sound'; path: string; seconds: number; wave: number[] } | { kind: 'picture'; path: string; file: string; width: number; height: number }

const playing = atom({ plugin: 'file-cards', key: 'playing' } as const, null, { shape: 'playing-1' })
const cards = new Map<string, Promise<Card | undefined>>()
const there = new Set<string>()
let home = ''
let stop: (() => void) | undefined
let run = 0

async function exists($: EngineInterface, path: string) {
  if (!there.has(path) && (await $.fs.exists(path).catch(() => false))) there.add(path)
  return there.has(path)
}

async function cardOf($: EngineInterface, path: string): Promise<Card | undefined> {
  const kind = kindOf(path)
  const file = kind && (await $.fs.stat(path).catch(() => undefined))
  if (!kind || !file || file.kind !== 'file') return undefined
  const key = `${path}\n${file.mtimeMs}`
  let card = cards.get(key)
  if (!card) {
    card = $.process.run([`${home}/.claude/scripts/file-card.py`, kind, path], { timeoutMs: 15_000 })
      .then(r => (r.exitCode === 0 ? ({ kind, path, ...JSON.parse(r.stdout) } as Card) : undefined))
      .catch(() => undefined)
    cards.set(key, card)
  }
  return card
}

const open = ($: EngineInterface, target: string) => $.process.run(['setsid', '-f', 'xdg-open', target])

async function play($: EngineInterface, path: string, from: number) {
  stop?.()
  const mine = ++run
  const { token } = await $.process.open({ argv: ['ffplay', '-nodisp', '-autoexit', '-loglevel', 'quiet', '-ss', from.toFixed(2), path] })
  const close = () => void $.process.close({ token }).catch(() => {})
  if (mine !== run) return close() // clicked again meanwhile
  stop = close
  await update($, playing, () => ({ path, from, at: Date.now(), run: mine }))
  void (async () => {
    for (;;) {
      const piece = (await $.process.read({ token })) as { text?: string } | undefined
      if (!piece || piece.text === undefined) break
    }
    if (mine === run) stop = undefined
    await update($, playing, (p: Playing | null) => (p?.run === mine && p.at !== null ? null : p))
  })().catch(() => {})
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    home = (await $.process.run(['printenv', 'HOME'])).stdout.trim()
    await update($, playing, () => null)
    $.ui.invalidate('ui.render') // replies drawn before this knew where home is
    return started
  })

  on('session.end', ($, e, next) => {
    run++
    stop?.()
    return next(e)
  })

  on('ui.message', async ($, e, next) => {
    const said = e.data as { path?: string; from?: number; play?: boolean } | null
    if (typeof said?.path !== 'string' || typeof said.from !== 'number') return next(e)
    const { path, from } = said
    if (said.play) {
      await play($, path, from).catch(() => $.ui.toast('Could not play this sound: is ffmpeg installed?'))
    } else {
      const mine = ++run
      stop?.()
      stop = undefined
      await update($, playing, () => ({ path, from, at: null, run: mine }))
    }
    return next(e)
  })

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    const { text } = e.props
    if (e.surface !== 'terminal' || e.props.isSummary || !home) return next(e)
    const folder = await $.session.cwd()
    const named = find(text, home, folder)
    const real = await Promise.all(named.map(f => exists($, f.path)))
    const found = named.filter((_, i) => real[i])
    if (found.length === 0 && !/https?:\/\//.test(text)) return next(e)

    await next(e) // others may watch replies; this draws it as Claude Code does, with links that answer a click
    const { Box, Text, Button, Image, Client, Markdown } = $.ui.resolve(e)
    const reply = (
      <Box marginTop={e.props.isFirstOfReply ? 1 : 0}>
        <Box width={2} flexShrink={0}><Text>{e.props.isFirstOfReply ? '●' : ' '}</Text></Box>
        <Box flexGrow={1} flexShrink={1} flexDirection="column">
          <Markdown key="reply" text={link(text, found)} onLinkPress={({ href }) => open($, href)} />
        </Box>
      </Box>
    )
    const paths = [...new Set(found.map(f => f.path))].filter(kindOf).slice(0, MOST_CARDS)
    const shown = (await Promise.all(paths.map(path => cardOf($, path)))).filter(card => card !== undefined)
    if (shown.length === 0) return reply

    const sounds = shown.filter(card => card.kind === 'sound')
    const pictures = shown.filter(card => card.kind === 'picture')
    const now = sounds.length > 0 ? await read($, playing) : null
    const room = Math.max(20, (e.viewport?.columns ?? 80) - 6)
    return (
      <Box flexDirection="column">
        {reply}
        {sounds.map((s, i) => {
          const isThis = now?.path === s.path
          const bars = Math.max(8, Math.min(s.wave.length, room - 22))
          const wave = Array.from({ length: bars }, (_, b) => s.wave[Math.floor((b * s.wave.length) / bars)]!)
          return (
            <Box marginTop={1} marginLeft={2} flexDirection="column">
              {sounds.length > 1 && <Text color={BONE}>{` ${s.path.split('/').pop()}`}</Text>}
              <Client key={`sound:${i}`} module="./player.tsx" height={1}
                props={{ id: `${e.requestId}:${i}`, path: s.path, seconds: s.seconds, wave, from: isThis ? now.from : 0, at: isThis ? now.at : null }} />
            </Box>
          )
        })}
        {pictures.length > 0 && (
          <Box marginTop={1} marginLeft={1} flexWrap="wrap" columnGap={2}>
            {pictures.map(p => {
              const most = Math.min(room, pictures.length > 1 ? 44 : 72)
              let rows = Math.max(1, Math.min(ROWS, Math.ceil(p.height / 20)))
              let columns = Math.round((rows * TALL * p.width) / p.height)
              if (columns > most) {
                columns = most
                rows = Math.max(1, Math.round((most * p.height) / p.width / TALL))
              }
              const name = p.path.split('/').pop()!
              return (
                <Button key={`picture:${p.path}`} label={`Open ${name}`} plain onPress={() => open($, p.path)}>
                  <Box flexDirection="column">
                    <Image source={{ file: p.file, format: 'png' }} columns={Math.max(1, Math.min(255, columns))} rows={rows} alt={name} />
                    {pictures.length > 1 && <Text color={ASH} wrap="truncate-end">{name.slice(0, Math.max(6, columns))}</Text>}
                  </Box>
                </Button>
              )
            })}
          </Box>
        )}
      </Box>
    )
  })
}
