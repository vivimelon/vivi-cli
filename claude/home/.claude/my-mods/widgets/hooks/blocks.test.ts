import { expect, test } from 'claude-code/testing'
import { problem, share, size, walk } from './blocks'
import type { Block } from './blocks'

test('a good widget passes, and mistakes are named', async () => {
  const ok = (...blocks: unknown[]) => problem({ blocks })
  expect(ok({ type: 'cards', items: [{ title: 'Train', facts: { Time: '5 hours' } }] }, { type: 'choices', options: ['Yes', { label: 'No', say: 'No thanks' }] })).toBe(undefined)
  expect(ok({ type: 'row', blocks: [{ type: 'progress', value: 0.5 }, { type: 'card', blocks: [{ type: 'text', text: 'hi' }] }] })).toBe(undefined)
  expect(problem({})).toContain('blocks')
  expect(ok({ type: 'video' })).toContain('type')
  expect(ok({ type: 'choices', options: ['a', 'b'], answer: 2 })).toContain('answer')
  expect(ok({ type: 'steps', items: ['a'], done: 'all' })).toContain('done')
  expect(ok({ type: 'row', blocks: [{ type: 'steps', items: [] }] })).toContain('steps')
  expect(ok(...Array.from({ length: 5 }, () => ({ type: 'big', text: 'x' })))).toContain('pictures')
})

test('blocks inside rows keep their own place', async () => {
  const blocks: Block[] = [{ type: 'text', text: 'a' }, { type: 'row', blocks: [{ type: 'text', text: 'b' }, { type: 'text', text: 'c' }] }]
  expect(walk(blocks).map(([at]) => at).join(' ')).toBe('0 1 1.0 1.1')
})

test('things go side by side only when they fit, and pictures keep their shape', async () => {
  expect(share(84, 3, 1, 20)).toBe(27)
  expect(share(50, 3, 1, 20)).toBe(undefined)
  expect(JSON.stringify(size(1100, 462, 84, 2.1))).toBe('{"columns":84,"rows":17}')
  expect(size(1000, 1500, 84, 2).rows).toBe(24)
})
