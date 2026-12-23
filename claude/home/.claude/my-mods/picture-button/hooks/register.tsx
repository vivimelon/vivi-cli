import type { Register } from 'claude-code'

// Only draws the button. kitty notices a click on it (~/.config/kitty/tab_bar.py)
// and slides up the picture tray (~/.config/kitty/pictures.py).
const ICON = '\u{F02E9}'
const LEFT = '\u{E0B6}', RIGHT = '\u{E0B4}' // round ends
const CALM = { pill: '#7A0F22', ink: '#F2E8DA' }
const BRIGHT = { pill: '#E0475E', ink: '#FFF6EA' }
const BRIGHT_FOR_MS = 3 * 60_000 // after a new screenshot
const CHECK_EVERY_MS = 3_000
// Under the typing line: the rule, the two status rows and the mode row
const ROWS_BELOW = 4

export const register: Register = on => {
  let brightUntil = 0
  let isBright = false

  on('session.start', async ($, e, next) => {
    const started = await next(e)
    const home = (await $.process.run(['printenv', 'HOME'])).stdout.trim()
    const folder = `${home}/Pictures/Screenshots`
    let seen = 0
    $.clock.every(CHECK_EVERY_MS, async () => {
      try {
        const now = await $.clock.now()
        const { mtimeMs } = await $.fs.stat(folder)
        if (mtimeMs !== seen) { // something in the folder changed: how old is the newest one?
          seen = mtimeMs
          const newest = Math.max(0, ...(await $.fs.list(folder)).map(f => f.mtimeMs))
          brightUntil = newest + BRIGHT_FOR_MS
        }
        if (now < brightUntil !== isBright) {
          isBright = now < brightUntil
          $.ui.invalidate('ui.render')
        }
      } catch {
        // no screenshots folder yet
      }
    })
    return started
  })

  on('ui.render', { component: 'BesidePrompt' }, ($, e, next) => {
    if (e.surface !== 'terminal') return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const { pill, ink } = isBright ? BRIGHT : CALM
    // No width of its own, so the prompt keeps its full width; the button floats
    // over the right end of the typing line.
    return (
      <Box width={0} height={1}>
        <Box position="absolute" right={1} bottom={ROWS_BELOW} width={5} height={1}>
          <Text color={pill}>{LEFT}</Text>
          <Text color={ink} backgroundColor={pill}>{` ${ICON} `}</Text>
          <Text color={pill}>{RIGHT}</Text>
        </Box>
      </Box>
    )
  })
}
