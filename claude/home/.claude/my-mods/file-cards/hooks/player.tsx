import type { ClientModule } from 'claude-code'

// One sound: ▶, its shape, the time. Click ▶ to play or pause, or anywhere on the shape to play from there.
export type Sound = { path: string; seconds: number; wave: number[]; from: number; at: number | null }
type State = { over: number; tick: number }

const PLAY = '\u{F040A}', PAUSE = '\u{F03E4}', BARS = '▁▂▃▄▅▆▇█'
const CRIMSON = '#E0475E', BRIGHT = '#FFF6EA', ASH = '#8A7E88'
const LEFT = 4 // columns before the shape

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
const now = (p: Sound) => Math.min(p.seconds, p.from + (p.at === null ? 0 : (Date.now() - p.at) / 1000))

let latest: Record<string, Sound> = {}

const Player: ClientModule<Sound & { id: string }, State> = (p, surface) => {
  const { Box, Text } = surface.elements
  latest[p.id] = p
  const { over, tick } = surface.state ?? { over: -1, tick: 0 }
  if (surface.state === undefined) {
    surface.setState({ over: -1, tick: 0 })
    surface.every(100, () => {
      if (latest[p.id]!.at !== null) surface.setState({ over: surface.state?.over ?? -1, tick: (surface.state?.tick ?? 0) + 1 })
    })
    surface.onPointer(e => {
      const s = latest[p.id]!
      const bar = e.x - LEFT
      if (e.type === 'down' && e.button === 'left') {
        if (bar >= 0 && bar < s.wave.length) surface.post({ path: s.path, from: (bar / s.wave.length) * s.seconds, play: true })
        else surface.post({ path: s.path, from: now(s) >= s.seconds ? 0 : now(s), play: s.at === null })
      }
      const at = e.type === 'leave' ? -1 : e.x
      if (at !== surface.state?.over) surface.setState({ over: at, tick: surface.state?.tick ?? 0 })
    })
  }
  void tick
  const time = now(p)
  const played = p.at === null && p.from === 0 ? 0 : Math.round((time / p.seconds) * p.wave.length)
  const shape = p.wave.map(v => BARS[Math.max(0, Math.min(7, Math.round(v * 7)))]).join('')
  const isOnButton = over >= 0 && (over < LEFT || over >= LEFT + p.wave.length)
  return (
    <Box height={1}>
      <Text color={isOnButton ? BRIGHT : CRIMSON}>{` ${p.at === null ? PLAY : PAUSE}  `}</Text>
      <Text color={CRIMSON}>{shape.slice(0, played)}</Text>
      <Text color={over >= LEFT && over < LEFT + p.wave.length ? BRIGHT : ASH}>{shape.slice(played)}</Text>
      <Text color={ASH}>{`  ${time > 0 ? `${clock(time)} / ` : ''}${clock(Math.max(1, Math.round(p.seconds)))} `}</Text>
    </Box>
  )
}
export default Player
