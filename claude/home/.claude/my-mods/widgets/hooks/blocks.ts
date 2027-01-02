// What Claude may put in a widget, and the check that it did so properly.
export type Option = string | { label: string; say?: string }
export type Item = { title: string; note?: string; facts?: Record<string, string | number>; best?: boolean; pick?: string | false }
export type Block =
  | { type: 'text'; text: string }
  | { type: 'table'; columns?: string[]; rows: (string | number)[][] }
  | { type: 'cards'; items: Item[] }
  | { type: 'steps'; items: string[]; done?: number[] }
  | { type: 'choices'; options: Option[]; answer?: number; why?: string }
  | { type: 'progress'; value: number; label?: string }
  | { type: 'input'; placeholder?: string; say?: string }
  | { type: 'row'; blocks: Block[] }
  | { type: 'card'; title?: string; blocks: Block[] }
  | Picture
export type Picture = { type: 'chart' | 'drawing' | 'big' | 'saved'; alt?: string; [more: string]: unknown }

export const DRAWN = ['chart', 'drawing', 'big', 'saved']
const TYPES = ['text', 'table', 'cards', 'steps', 'choices', 'progress', 'input', 'row', 'card', ...DRAWN]
const MOST_BLOCKS = 24
const MOST_PICTURES = 4

export const isPicture = (b: Block): b is Picture => DRAWN.includes(b.type)
export const labelOf = (o: Option) => (typeof o === 'string' ? o : o.label)
export const sayOf = (o: Option) => (typeof o === 'string' ? o : (o.say ?? o.label))

/** Every block with its place, the ones inside rows and cards too. */
export function walk(blocks: readonly Block[], at = ''): [string, Block][] {
  return blocks.flatMap((b, i) => {
    const place = at ? `${at}.${i}` : `${i}`
    return [[place, b] as [string, Block], ...(b.type === 'row' || b.type === 'card' ? walk(b.blocks, place) : [])]
  })
}

const isText = (v: unknown): v is string => typeof v === 'string' && v.trim() !== ''
const isList = (v: unknown): v is unknown[] => Array.isArray(v) && v.length > 0
const isCell = (v: unknown) => typeof v === 'string' || typeof v === 'number'

function wrong(b: any, depth: number): string | undefined {
  if (!b || typeof b !== 'object' || !TYPES.includes(b.type)) return `a block's "type" is one of ${TYPES.join(', ')}`
  const needs = (ok: boolean, what: string) => (ok ? undefined : `${b.type} needs ${what}`)
  switch (b.type) {
    case 'text':
      return needs(isText(b.text), '"text"')
    case 'table':
      return needs(isList(b.rows) && b.rows.every((r: unknown) => isList(r) && r.every(isCell)) && (b.columns === undefined || (isList(b.columns) && b.columns.every(isCell))),
        '"rows": [[...]] of words or numbers, and "columns" as a list')
    case 'cards':
      return needs(isList(b.items) && b.items.length <= 6 && b.items.every((i: any) => isText(i?.title) && (i.facts === undefined || (typeof i.facts === 'object' && i.facts && Object.values(i.facts).every(isCell)))),
        '1 to 6 "items", each with a "title" and "facts" as {"name": "value"}')
    case 'steps':
      return needs(isList(b.items) && b.items.length <= 30 && b.items.every(isText), '1 to 30 "items", each a few words') ??
        needs(b.done === undefined || (Array.isArray(b.done) && b.done.every(Number.isInteger)), '"done" as a list of positions, from 0')
    case 'choices':
      return needs(isList(b.options) && b.options.length <= 8 && b.options.every((o: any) => isText(o) || isText(o?.label)), '1 to 8 "options"') ??
        needs(b.answer === undefined || (Number.isInteger(b.answer) && b.answer >= 0 && b.answer < b.options.length), '"answer" as the position of the right option, from 0')
    case 'progress':
      return needs(typeof b.value === 'number' && b.value >= 0 && b.value <= 1, '"value" between 0 and 1')
    case 'row':
    case 'card':
      if (depth >= 3) return 'rows and cards go at most 3 deep'
      if (b.type === 'row' && isList(b.blocks) && b.blocks.length > 4) return 'a row holds at most 4 blocks'
      if (!isList(b.blocks)) return `${b.type} needs "blocks"`
      for (const inside of b.blocks) {
        const bad = wrong(inside, depth + 1)
        if (bad) return bad
      }
  }
  return undefined
}

/** What is wrong with a widget, in words Claude can act on; undefined when it is fine. */
export function problem(input: any): string | undefined {
  if (!isList(input?.blocks)) return '"blocks" must be a list with at least one block'
  for (const b of input.blocks) {
    const bad = wrong(b, 0)
    if (bad) return bad
  }
  const all = walk(input.blocks as Block[])
  if (all.length > MOST_BLOCKS) return `at most ${MOST_BLOCKS} blocks; show the main thing only`
  if (all.filter(([, b]) => isPicture(b)).length > MOST_PICTURES) return `at most ${MOST_PICTURES} pictures in one widget`
  return undefined
}

/** How wide each of `n` things side by side is, or undefined when they should go under each other. */
export function share(width: number, n: number, gap: number, least: number) {
  const each = Math.floor((width - gap * (n - 1)) / n)
  return each >= least ? each : undefined
}

/** Columns and rows for a picture, keeping its shape. */
export function size(width: number, height: number, room: number, tall: number, most = 24) {
  let columns = Math.min(255, Math.max(4, room))
  let rows = Math.max(1, Math.round((columns * height) / width / tall))
  if (rows > most) {
    rows = most
    columns = Math.max(4, Math.min(columns, Math.round((rows * tall * width) / height)))
  }
  return { columns, rows }
}
