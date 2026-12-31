import { expect, test } from 'claude-code/testing'
import { clean, goDown, goUp } from './find'

const at = (first: number) => ({ first, last: 4, of: 5 })

test('up goes to the prompt just sent, then the one above, and stops at the first', async () => {
  expect(goUp([null, null, null], true, 0)).toBe(2) // at the bottom, reading a long answer
  expect(goUp([null, null, at(0)], false, 2)).toBe(1) // already on it
  expect(goUp([null, null, at(2)], false, 2)).toBe(2) // on it, but its top is cut off
  expect(goUp([null, null, null], false, 1)).toBe(1) // halfway through an older answer
  expect(goUp([at(0), null, null], false, 0)).toBe(0)
})

test('down goes to the next one and stops at the last', async () => {
  expect(goDown([at(0), null, null], false, 0)).toBe(1)
  expect(goDown([null, null, null], false, 1)).toBe(2)
  expect(goDown([null, null, at(0)], false, 2)).toBe(2)
})

test('names leave out what you did not type', async () => {
  expect(clean('<command-name>/latest</command-name><command-args>2</command-args>')).toBe('/latest 2')
  expect(clean('hi\n\n<system-reminder>x</system-reminder>there')).toBe('hi there')
})
