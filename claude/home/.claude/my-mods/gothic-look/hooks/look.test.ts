import { expect, test } from 'claude-code/testing'

import { ROSES } from './roses'

test('draws the roses on desktop', async ($) => {
  const ui = await $.ui.render({ component: 'Backdrop', surface: 'desktop', requestId: 'b', props: { scene: 'gothic-roses' } } as never)
  expect(JSON.stringify(ui).includes('Gothic roses drawn in ASCII')).toBe(true)
})

// The app rewrites a no-break space as '&nbsp;' and then drops the scene.
test('survives the rewrite the desktop app does', () => {
  expect(ROSES.includes('\u00a0')).toBe(false)
  expect(ROSES.length < 120000).toBe(true)
})
