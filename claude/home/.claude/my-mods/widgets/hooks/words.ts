// Read by Claude only when a widget is first needed. The short hint that is always there is in CLAUDE.md, put there by `vivi apply` (vivi_cli/plan.py).
export const describe = (saved: string[]) => `Shows a widget in the chat, in the person's theme colours. It replaces long text: write at most one line before it, and never repeat its content.

Use the smallest widget that does the job. Use real facts only; never invent numbers to fill a chart. Write names and labels in a few words.

"done": true when the widget finishes your reply (usual). false when you still have work or words to add after it.

"blocks", drawn top to bottom:
- {"type":"text","text"} markdown, a line or two
- {"type":"cards","items":[{"title","note","facts":{"Time":"5 hours"},"best":true,"pick":"Pick"}]} options side by side, 2-4, same facts in each. "best" marks your advice. The button sends "I pick <title>" to you; "pick":false leaves it out
- {"type":"table","columns":[],"rows":[[]]}
- {"type":"steps","items":["..."],"done":[0]} a list the person ticks off; you are not told
- {"type":"choices","options":["..." or {"label","say"}]} buttons; a click sends the words to you as the person's message. For a quiz add "answer": position of the right one (from 0) and "why": checked on the spot, you are not told
- {"type":"input","placeholder"} a text box whose words are sent to you
- {"type":"progress","value":0.4,"label"}
- {"type":"row","blocks":[]} side by side; {"type":"card","title","blocks":[]} a framed group
- {"type":"chart","kind":"bar|bars|line|area|pie|donut|scatter","labels":[],"values":[],"unit":"₹"} or "series":[{"name","values"}] for several (at most 6). "bars" lies down, for long names. scatter values are [x,y] pairs. null is a gap in a line
- {"type":"big","text":"水"} a few very large letters
- {"type":"drawing","alt","svg"} any illustration, diagram, map or timeline as SVG
- {"type":"saved","name"} a drawing kept earlier${saved.length ? `: ${saved.join(', ')}` : ' (none yet)'}

Drawings: <svg viewBox="0 0 640 300"> (wide, not tall), font-size 15 or more, nothing overlapping, short labels (a letter is about 0.6 of the font size wide, so check they fit). Colours by name, so they fit the theme: $bg $surface $border $muted $text $bright $accent $red $green $yellow $blue $magenta $cyan. The background is $surface; shadows are $bg. Shapes, paths, gradients and text work; scripts, CSS animation, <foreignObject> and outside files do not. "alt" says what it shows. Add "save":"solar-eclipse" to keep one worth showing again.

Animation, only when movement explains something: add "seconds" (1-8) and "move":[{"id":"moon", ...}] to a drawing, where id is an element's id. Each entry takes lists of two or more stops: "x" and "y" (shift from where it is drawn), "turn" (degrees), "grow" (1 = as drawn), "fade" (0-1), "draw" ([0,1] = the line draws itself, good for handwriting and arrows). Optional: "when":[0,0.5] the part of the time it moves in, "steady":true for even speed, "around":[x,y] the point it turns about. It plays once, ends on its last frame, and the person can replay it.`

const any = { type: 'object', properties: { type: { type: 'string' } }, required: ['type'] }
export const SCHEMA = {
  type: 'object',
  properties: {
    title: { type: 'string', description: 'A few words' },
    blocks: { type: 'array', items: any, minItems: 1 },
    done: { type: 'boolean' },
  },
  required: ['blocks', 'done'],
}
