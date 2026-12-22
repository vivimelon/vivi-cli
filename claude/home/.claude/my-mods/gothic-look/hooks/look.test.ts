import { expect, test } from 'claude-code/testing'

test('draws the roses on desktop', async ($) => {
  const ui = await $.ui.render({ component: 'Backdrop', surface: 'desktop', requestId: 'b', props: { scene: 'gothic-roses' } } as never)
  const drawn = JSON.stringify(ui)
  expect(drawn.includes('Gothic roses drawn in ASCII')).toBe(true)
})
