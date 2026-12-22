import type { Register, ThemeSetArgs } from 'claude-code'

import { makeColors } from './make-colors.js'
import { ROSES } from './roses'

const { theme, problems } = makeColors({
  label: 'Gothic',
  only: 'dark',
  roles: { accent: '#e0475e', danger: '#f2697d', success: '#93b57f', warning: '#d9b26a', pro: '#c07fc8' },
  dark: {
    gray: {
      anchors: {
        'surface-0': '#0e0b10',
        'surface-1': '#151017',
        'surface-2': '#1c1620',
        'surface-3': '#251d29',
        'text-primary': '#d9cfc1',
        'text-secondary': '#beb3a9',
        'text-muted': '#a39aa1',
      },
    },
  },
})

const LOOK: ThemeSetArgs = {
  colors: theme,
  overrideColorScheme: 'dark',
  backdrop: { scene: 'gothic-roses', glass: { blur: 3, tint: '#0e0b10', opacity: 0.72 } },
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const unpainted = problems.find(line => line.startsWith("Desktop won't paint"))
    if (unpainted !== undefined) $.ui.log(unpainted)
    // The terminal draws no look: it keeps its own Gothic theme.
    await $.theme.set(LOOK)
    return next(e)
  })

  on('ui.render', { component: 'Backdrop' }, ($, e, next) => {
    if ((e.surface !== 'desktop' && e.surface !== 'mobile') || e.props.scene !== 'gothic-roses') return next(e)
    const { Svg } = $.ui.resolve(e)
    return <Svg source={ROSES} alt="Gothic roses drawn in ASCII characters" />
  })
}
