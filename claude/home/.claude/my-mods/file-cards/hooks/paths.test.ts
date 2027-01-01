import { expect, test } from 'claude-code/testing'
import { find, kindOf, link } from './paths'

const paths = (text: string) => find(text, '/home/me', '/work').map(f => f.path)

test('finds files in code, links and plain words', async () => {
  expect(paths('Listen: `/a/b c.mp3` (10 s)')).toEqual(['/a/b c.mp3'])
  expect(paths('See ~/x/y.png, and /etc/hosts.')).toEqual(['/home/me/x/y.png', '/etc/hosts'])
  expect(paths('[the clip](/a/b.wav) and [it](file:///a/c%20d.wav)')).toEqual(['/a/b.wav', '/a/c d.wav'])
  expect(paths('`src/app.ts:12` and `README.md`')).toEqual(['/work/src/app.ts', '/work/README.md'])
})

test('leaves other things alone', async () => {
  expect(paths('https://a.com/b/c.png and/or 1/2, `npm run build`, `a | b/c.txt`, [x](https://a.com/d.png)')).toEqual([])
  expect(paths('```\n/a/b.mp3\n```\nthen `/c.mp3`')).toEqual(['/c.mp3'])
})

test('makes links a click can open', async () => {
  const text = 'Listen: `/a/b (1).mp3`.'
  expect(link(text, find(text, '', ''))).toBe('Listen: [/a/b (1).mp3](file:///a/b%20%281%29.mp3).')
  expect(kindOf('/a.MP3')).toBe('sound')
  expect(kindOf('/a.txt')).toBe(undefined)
})
