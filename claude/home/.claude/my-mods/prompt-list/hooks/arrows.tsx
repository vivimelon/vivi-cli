import type { ClientModule } from 'claude-code'

// The two arrows, three cells each; the one under the pointer brightens. kitty handles the click.
// kitty finds them by these icons, three cells apart: change them in ~/.config/kitty/tab_bar.py too.
const UP = '\u{F0143}', DOWN = '\u{F0140}'
const CRIMSON = '#E0475E', BRIGHT = '#FFF6EA', WIDE = 3

const Arrows: ClientModule<null, 'up' | 'down' | 'none'> = (_, surface) => {
  const { Box, Text } = surface.elements
  if (surface.state === undefined) {
    surface.setState('none')
    surface.onPointer(e => {
      const over = e.type === 'leave' ? 'none' : e.x < WIDE ? 'up' : 'down'
      if (over !== surface.state) surface.setState(over)
    })
  }
  return (
    <Box width={WIDE * 2} height={1}>
      <Text color={surface.state === 'up' ? BRIGHT : CRIMSON}>{` ${UP} `}</Text>
      <Text color={surface.state === 'down' ? BRIGHT : CRIMSON}>{` ${DOWN} `}</Text>
    </Box>
  )
}
export default Arrows
