// Plain logic, no drawing: which prompt to jump to, and how prompts are read and named.

export type Prompt = {
  ids: string[] // the ids its row in the chat may go by
  isQueued?: boolean // sent while Claude was still working
  at: number // seconds
  time: string
  day: string
  text: string
}
export type Shown = { first: number; last: number; of: number } | null | undefined

// Prints one line per prompt you typed, also those sent while Claude was still working.
export const READ = `grep -a '"origin":{"kind":"human"' "$1" | jq -Rrc '
fromjson? | select(.isSidechain != true and .isMeta != true)
| (if .type == "user" then .message.content
   elif .attachment.type == "queued_command" then .attachment.prompt else null end) as $c
| select($c != null)
| (if ($c | type) == "string" then $c else [$c[] | select(.type == "text") | .text] | join(" ") end) as $t
| ((.timestamp | sub("\\\\.[0-9]+"; "")) | fromdateiso8601) as $at
| { isQueued: (.type != "user"), ids: ([.uuid, .attachment.source_uuid] | map(select(. != null))), at: $at,
    time: ($at | strflocaltime("%H:%M")), day: ($at | strflocaltime("%b %-d")), text: $t[0:3000] }'`

export function parse(out: string): Prompt[] {
  const list = out.split('\n').filter(Boolean).map(line => JSON.parse(line) as Prompt)
  return list.filter(p => p.text.trim()).sort((a, b) => a.at - b.at)
}

export function clean(text: string): string {
  const command = /<command-name>([^<]*)<\/command-name>/.exec(text)
  if (command) {
    const args = /<command-args>([^<]*)<\/command-args>/.exec(text)
    return `${command[1]} ${args?.[1] ?? ''}`.trim()
  }
  return text
    .replace(/<system-reminder>[\s\S]*?<\/system-reminder>/g, ' ')
    .replace(/<\/?bash-input>/g, ' ')
    .replace(/\[Image #\d+\]/g, '\u{F02E9} ')
    .replace(/<\/?pasted_content[^>]*>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

// Before Haiku has named it: the first few words.
export function firstWords(text: string): string {
  const words = clean(text).split(' ')
  const short = words.slice(0, 6).join(' ')
  return words.length > 6 ? `${short}…` : short
}

// Up: the top of the prompt whose answer is on screen; already there, the one above it.
// `above` is the prompt last known to sit above the screen while none is in view.
export function goUp(shown: Shown[], isAtFoot: boolean, above: number): number {
  const top = shown.findIndex(s => s)
  if (top === -1) return isAtFoot ? shown.length - 1 : Math.max(0, Math.min(above, shown.length - 1))
  return shown[top]!.first > 0 ? top : Math.max(0, top - 1)
}

export function goDown(shown: Shown[], isAtFoot: boolean, above: number): number {
  const top = shown.findIndex(s => s)
  if (top === -1 && isAtFoot) return shown.length - 1
  return Math.min(shown.length - 1, (top === -1 ? above : top) + 1)
}

export function matches(p: Prompt, title: string, typed: string): boolean {
  const all = `${title} ${clean(p.text)} ${p.day} ${p.time}`.toLowerCase()
  return typed.toLowerCase().split(' ').every(word => all.includes(word))
}
