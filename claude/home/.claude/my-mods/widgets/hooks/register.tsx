import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'
import type { Marks } from '../types'
import { isPicture, labelOf, problem, sayOf, share, size, walk } from './blocks'
import type { Block, Picture } from './blocks'
import { describe, SCHEMA } from './words'

// Claude calls the tool `show` with a few facts; this draws them as a widget in the chat. ~/.claude/scripts/widget-draw.py makes the pictures
// (charts, drawings, frames of an animation), and ~/.claude/scripts/widget-theme.json, written by `vivi apply`, holds the theme's colours.
const TOOL = 'mcp__widgets__show'
const WIDEST = 88
const KEEP = 300 // widgets whose ticks and picks are remembered
type Drawn = { file: string; width: number; height: number; frames?: number; fps?: number }
type Theme = Record<'bg' | 'surface' | 'border' | 'muted' | 'text' | 'bright' | 'accent' | 'green' | 'red', string>

const marks = atom({ plugin: 'widgets', key: 'marks' } as const, {}, { shape: 'marks-1' })
const playing = atom({ plugin: 'widgets', key: 'playing' } as const, null, { shape: 'playing-1' })
const pictures = new Map<string, Promise<Drawn | string>>()
const frame = new Map<string, number>() // the frame each animation stopped at
let home = ''
let theme: Theme | undefined
let stop: (() => void) | undefined

/** The picture of a block, or what is wrong with it. */
function drawn($: EngineInterface, block: Picture): Promise<Drawn | string> {
  const { alt: _, ...rest } = block
  const key = JSON.stringify(rest)
  let picture = pictures.get(key)
  if (!picture) {
    picture = $.process.run([`${home}/.claude/scripts/widget-draw.py`, key], { timeoutMs: 30_000 })
      .then(r => (r.exitCode === 0 ? (JSON.parse(r.stdout) as Drawn) : r.stderr.trim() || 'could not draw this'))
      .catch(() => 'could not draw this')
    pictures.set(key, picture)
    void picture.then(p => typeof p === 'string' && pictures.delete(key))
  }
  return picture
}

async function play($: EngineInterface, requestId: string, key: string, pic: Drawn, isLoop: boolean) {
  stop?.()
  const id = `${requestId}:${key}`, last = pic.frames! - 1
  let i = 0, rest = 0, refused = 0, isBusy = false
  const timer = $.clock.every(Math.round(1000 / pic.fps!), async () => {
    if (isBusy) return
    if (rest > 0) return void rest--
    isBusy = true
    const sent = await $.ui.blit({ requestId, key, source: { file: pic.file.replace('%d', String(i)), format: 'png' } }).catch(() => ({ deny: 'gone' }))
    isBusy = false
    if (stop !== end) return
    if (sent?.deny) {
      if (++refused > 60) end() // scrolled away or closed
      return
    }
    refused = 0
    frame.set(id, i)
    if (i < last) i++
    else if (isLoop) [i, rest] = [0, pic.fps!]
    else end()
  })
  const end = () => {
    timer.cancel()
    if (stop === end) stop = undefined
    void update($, playing, p => (p === id ? null : p)).catch(() => {})
  }
  stop = end
  await update($, playing, () => id)
}

/** Remembers a tick or a pick, in this chat and after it is reopened. */
async function mark($: EngineInterface, id: string, place: string, change: (was: number[] | string | undefined) => number[] | string) {
  const kept = ((await $.store.get(`w:${id}`)) ?? {}) as Marks
  const all = await update($, marks, m => {
    const mine = { ...kept, ...m[id] }
    return { ...m, [id]: { ...mine, [place]: change(mine[place]) } }
  })
  const now = (all as unknown as Record<string, Marks> | undefined)?.[id] ?? (await read($, marks))[id]
  if (now) await $.store.set(`w:${id}`, now)
}

const send = ($: EngineInterface, text: string) => $.prompt.submit({ text, asUser: true, consent: 'Clicked in a widget' })

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    home = (await $.process.run(['printenv', 'HOME'])).stdout.trim()
    theme = JSON.parse(await $.fs.read(`${home}/.claude/scripts/widget-theme.json`)) as Theme
    if (e.surface !== 'terminal' || e.isInteractive === false) return started // nothing could draw them
    const saved = await $.process.run(['sh', '-c', 'cd "${XDG_DATA_HOME:-$HOME/.local/share}/vivi-widgets" 2>/dev/null && ls -t | sed -n "s/\\.json$//p" | head -40'])
    await $.tool.register({
      name: 'show',
      description: describe(saved.stdout.split('\n').filter(Boolean)),
      inputSchema: SCHEMA,
      isConcurrencySafe: true,
      searchHint: 'show a widget: compare, steps, chart, choices, quiz, drawing, diagram, animation',
      whenToUse: 'When a comparison, steps, a chart, a choice, a quiz or a drawing beats long text',
      title: 'Widget',
    })
    await update($, playing, () => null)
    $.ui.invalidate('ui.render')
    const keys = (await $.store.keys()).filter(k => k.startsWith('w:'))
    for (const old of keys.slice(0, Math.max(0, keys.length - KEEP))) await $.store.delete(old)
    return started
  })

  on('session.end', ($, e, next) => {
    stop?.()
    return next(e)
  })

  // Only the chat itself shows widgets, and showing one never needs a permission question
  on('tool.offer', { tool: TOOL }, ($, e, next) => (e.agentId ? { isOffered: false } : next(e)))
  on('tool.check', { tool: TOOL }, () => ({ decision: 'allow' }))

  on('tool.run', { tool: TOOL }, async ($, e) => {
    const input = e as unknown as { blocks: Block[]; done?: boolean; tool_use_id: string }
    const bad = problem(input)
    if (bad) return { deny: `Not shown: ${bad}.` }
    const places = walk(input.blocks).filter((p): p is [string, Picture] => isPicture(p[1]))
    const made = await Promise.all(places.map(([, b]) => drawn($, b)))
    const failed = made.find(p => typeof p === 'string')
    if (failed) return { deny: `Not shown: ${failed}.` }
    const moving = made.findIndex(p => (p as Drawn).frames)
    if (moving >= 0) {
      frame.set(`${input.tool_use_id}:${places[moving]![0]}`, 0)
      void play($, input.tool_use_id, places[moving]![0], made[moving] as Drawn, false).catch(() => {})
    }
    return { result: 'Shown.', isEnd: input.done !== false }
  })

  on('ui.render', { component: 'ToolResult' }, ($, e, next) => {
    if (e.props.tool !== TOOL || e.surface !== 'terminal' || e.props.isErrored) return next(e)
    const { Box } = $.ui.resolve(e)
    return <Box />
  })

  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    const { tool, isRunning, isErrored, isInterrupted, input } = e.props
    if (tool !== TOOL || e.surface !== 'terminal' || !theme || !home) return next(e)
    const { Box, Text, Button, Input, Image, Markdown } = $.ui.resolve(e)
    const c = theme
    if (isErrored || isInterrupted) return <Box marginTop={1}><Text color={c.muted}>● A widget that did not work out</Text></Box>
    // While Claude is still writing the widget, only part of it is here: that is not a mistake
    if (isRunning || e.props.output === undefined || problem(input)) return <Box marginTop={1}><Text color={c.muted}>● Drawing…</Text></Box>

    const { title, blocks } = input as { title?: string; blocks: Block[] }
    const id = e.requestId
    const mine: Marks = (await read($, marks))[id] ?? ((await $.store.get(`w:${id}`)) as Marks | undefined) ?? {}
    const now = await read($, playing)
    const cell = (await $.state.get({ plugin: 'engine', key: 'cellPixels' } as const)).value
    const tall = cell?.width ? cell.height / cell.width : 2.1
    const images = new Map<string, Drawn | string>(await Promise.all(
      walk(blocks).filter((p): p is [string, Picture] => isPicture(p[1])).map(async ([at, b]) => [at, await drawn($, b)] as const)))

    const button = (key: string, label: string, look: 'main' | 'plain' | 'right' | 'wrong', onPress: () => unknown, width?: number) => {
      const fill = { main: c.accent, plain: c.border, right: c.green, wrong: c.red }[look]
      const words = label.length + 2 > (width ?? 999) ? `${label.slice(0, width! - 3)}…` : label
      const pad = Math.max(2, (width ?? words.length + 4) - words.length)
      const left = Math.floor(pad / 2)
      return (
        <Button key={key} label={label} plain onPress={async () => void (await onPress())}>
          <Text backgroundColor={fill} color={look === 'plain' ? c.bright : c.bg} bold={look !== 'plain'}>{' '.repeat(left) + words + ' '.repeat(pad - left)}</Text>
        </Button>
      )
    }

    const draw = (b: Block, at: string, width: number): any => {
      switch (b.type) {
        case 'text':
          return <Box width={width}><Markdown text={b.text} /></Box>
        case 'table': {
          const rows = b.rows.map(r => r.map(String))
          const n = Math.max(b.columns?.length ?? 0, ...rows.map(r => r.length))
          const natural = Array.from({ length: n }, (_, i) => Math.max(String(b.columns?.[i] ?? '').length, ...rows.map(r => (r[i] ?? '').length)))
          const room = width - 2 * (n - 1), total = natural.reduce((a, x) => a + x, 0)
          const wide = natural.map(x => (total <= room ? x : Math.max(3, Math.floor((x * room) / total))))
          const isNumber = wide.map((_, i) => rows.every(r => /^[^a-z]*\d[\d.,%kMB]*$/i.test(r[i] ?? '')))
          const line = (r: readonly (string | number)[], isHead: boolean) => (
            <Box columnGap={2}>
              {wide.map((w, i) => (
                <Box width={w} flexShrink={0} justifyContent={isNumber[i] ? 'flex-end' : 'flex-start'}>
                  <Text color={isHead ? c.muted : i === 0 ? c.bright : c.text}>{String(r[i] ?? '')}</Text>
                </Box>
              ))}
            </Box>
          )
          return (
            <Box flexDirection="column" width={width}>
              {b.columns && line(b.columns, true)}
              {b.columns && <Text color={c.border}>{'─'.repeat(Math.min(width, wide.reduce((a, x) => a + x, 0) + 2 * (n - 1)))}</Text>}
              {rows.map(r => line(r, false))}
            </Box>
          )
        }
        case 'cards': {
          const each = share(width, b.items.length, 1, 20) ?? width
          const names = [...new Set(b.items.flatMap(i => Object.keys(i.facts ?? {})))]
          const hasNote = b.items.some(i => i.note || i.best)
          return (
            <Box width={width} columnGap={1} flexDirection={each === width ? 'column' : 'row'}>
              {b.items.map(i => {
                const isPicked = mine[at] === i.title
                const note = i.note ?? (i.best ? 'Best fit' : '')
                return (
                  <Box flexDirection="column" width={each} borderStyle="round" borderColor={i.best || isPicked ? c.accent : c.border} paddingX={1}>
                    <Box flexDirection="column" flexGrow={1}>
                      <Text bold color={c.bright}>{i.title}</Text>
                      {hasNote && (note || each !== width) && <Text color={i.best ? c.accent : c.muted}>{note || ' '}</Text>}
                    </Box>
                    <Box flexDirection="column" marginTop={names.length ? 1 : 0}>
                      {names.map(n => each === width || n.length + String(i.facts?.[n] ?? '–').length + 2 <= each - 4
                        ? <Box justifyContent="space-between" columnGap={1}><Text color={c.muted}>{n}</Text><Text color={c.bright}>{String(i.facts?.[n] ?? '–')}</Text></Box>
                        : <Box flexDirection="column"><Text color={c.muted}>{n}</Text><Text color={c.bright}>{String(i.facts?.[n] ?? '–')}</Text></Box>)}
                    </Box>
                    {i.pick !== false && (
                      <Box marginTop={1}>
                        {button(`${at}:${i.title}`, isPicked ? '✓ Picked' : (i.pick ?? 'Pick'), i.best || isPicked ? 'main' : 'plain', async () => {
                          await mark($, id, at, () => i.title)
                          await send($, `I pick ${i.title}`)
                        }, each - 4)}
                      </Box>
                    )}
                  </Box>
                )
              })}
            </Box>
          )
        }
        case 'steps': {
          const done = (Array.isArray(mine[at]) ? mine[at] : (b.done ?? [])) as number[]
          const full = Math.round(((width - 10) * done.length) / b.items.length)
          return (
            <Box flexDirection="column" width={width}>
              {b.items.map((s, i) => {
                const isDone = done.includes(i)
                return (
                  <Button key={`${at}:${i}`} label={s} plain onPress={() => mark($, id, at, was => {
                    const old = Array.isArray(was) ? was : (b.done ?? [])
                    return old.includes(i) ? old.filter(x => x !== i) : [...old, i]
                  })}>
                    <Text color={c.muted}>[</Text><Text bold color={c.green}>{isDone ? '✓' : ' '}</Text><Text color={c.muted}>] </Text><Text color={isDone ? c.muted : c.bright}>{s}</Text>
                  </Button>
                )
              })}
              <Box marginTop={1}>
                <Text color={c.accent}>{'━'.repeat(full)}</Text><Text color={c.border}>{'━'.repeat(Math.max(0, width - 10 - full))}</Text>
                <Text color={c.muted}>{`  ${done.length} of ${b.items.length}`}</Text>
              </Box>
            </Box>
          )
        }
        case 'choices': {
          const picked = mine[at]
          const isQuiz = b.answer !== undefined
          const longest = Math.max(...b.options.map(o => labelOf(o).length)) + 6
          const across = [4, 3, 2].find(n => n <= b.options.length && b.options.length % n === 0 && share(width, n, 2, longest)) ?? (share(width, 2, 2, longest) ? 2 : 1)
          const each = share(width, across, 2, 1)!
          return (
            <Box flexDirection="column" width={width} rowGap={1}>
              <Box flexWrap="wrap" columnGap={2} rowGap={1} width={width}>
                {b.options.map((o, i) => {
                  const label = labelOf(o), isMine = picked === String(i)
                  const isRight = isQuiz && picked !== undefined && i === b.answer
                  return button(`${at}:${i}`, `${isRight || (isMine && !isQuiz) ? '✓ ' : isMine ? '✗ ' : ''}${label}`, isRight ? 'right' : isMine ? (isQuiz ? 'wrong' : 'main') : 'plain', async () => {
                    if (isQuiz && picked !== undefined) return
                    await mark($, id, at, () => String(i))
                    if (!isQuiz) await send($, sayOf(o))
                  }, each)
                })}
              </Box>
              {isQuiz && picked !== undefined && <Text color={c.text}>{`${picked === String(b.answer) ? 'Right!' : `It is ${labelOf(b.options[b.answer!]!)}.`}${b.why ? ` ${b.why}` : ''}`}</Text>}
            </Box>
          )
        }
        case 'progress': {
          const tail = `  ${b.label ?? `${Math.round(b.value * 100)}%`}`
          const long = Math.max(5, width - tail.length), full = Math.round(long * b.value)
          return <Box width={width}><Text color={c.accent}>{'━'.repeat(full)}</Text><Text color={c.border}>{'━'.repeat(long - full)}</Text><Text color={c.text}>{tail}</Text></Box>
        }
        case 'input':
          return <Box width={width}><Input key={`${at}:input`} placeholder={b.placeholder ?? 'Type here'} submitLabel="send" onSubmit={text => void (text.trim() && send($, text))} /></Box>
        case 'row': {
          const each = share(width, b.blocks.length, 2, 24)
          return <Box width={width} columnGap={2} rowGap={1} flexDirection={each ? 'row' : 'column'}>{b.blocks.map((x, i) => draw(x, `${at}.${i}`, each ?? width))}</Box>
        }
        case 'card':
          return (
            <Box flexDirection="column" width={width} borderStyle="round" borderColor={c.border} paddingX={1} rowGap={1}>
              {b.title && <Text bold color={c.bright}>{b.title}</Text>}
              {b.blocks.map((x, i) => draw(x, `${at}.${i}`, width - 4))}
            </Box>
          )
        default: {
          const pic = images.get(at)
          const alt = (b as Picture).alt ?? title ?? 'A picture'
          if (!pic || typeof pic === 'string') return <Text color={c.muted}>{alt}</Text>
          const { columns, rows } = size(pic.width, pic.height, width, tall)
          const file = pic.frames ? pic.file.replace('%d', String(frame.get(`${id}:${at}`) ?? pic.frames - 1)) : pic.file
          const isPlaying = now === `${id}:${at}`
          return (
            <Box flexDirection="column" width={width}>
              <Image key={at} source={{ file, format: 'png' }} columns={columns} rows={rows} alt={alt} />
              {pic.frames && (
                <Button key={`${at}:play`} label={isPlaying ? 'Pause' : 'Play'} plain onPress={() => (isPlaying ? stop?.() : play($, id, at, pic, true))}>
                  <Text color={c.accent}>{isPlaying ? '⏸ Pause' : '▶ Play'}</Text>
                </Button>
              )}
            </Box>
          )
        }
      }
    }

    const width = Math.max(24, Math.min(WIDEST, (e.viewport?.columns ?? 80) - 4))
    return (
      <Box marginTop={1} marginLeft={2} width={width} flexDirection="column" backgroundColor={c.surface} paddingX={2} paddingY={1} rowGap={1}>
        {title && <Text bold color={c.bright}>{title}</Text>}
        {blocks.map((b, i) => draw(b, `${i}`, width - 4))}
      </Box>
    )
  })
}
