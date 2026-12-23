import type { Register } from 'claude-code'

// The card itself is ~/.claude/scripts/chat-card.py; it stays hidden while you are
// looking at the chat. This passes it what to show and hands your answer to Claude.
export const register: Register = on => {
  let script = ''
  let doneCard: (() => void) | undefined

  on('session.start', async ($, e, next) => {
    const started = await next(e)
    const home = (await $.process.run(['printenv', 'HOME'])).stdout.trim()
    script = `${home}/.claude/scripts/chat-card.py`
    await $.process.run([script, '--register'])
    return started
  })

  on('turn.start', ($, e, next) => {
    if (e.agentId === undefined) doneCard?.()
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    const done = await next(e)
    if (e.agentId !== undefined || e.reason === 'aborted' || !script) return done
    const session = await $.session.id()
    doneCard?.()
    void (async () => {
      const { token } = await $.process.open({ argv: [script] })
      const close = () => void $.process.close({ token }).catch(() => {})
      doneCard = close
      await $.process.send({ token, text: JSON.stringify({ kind: 'done', session, text: e.answer }) + '\n' })
      const said = await readAll(() => $.process.read({ token }))
      if (doneCard === close) doneCard = undefined
      if (said?.reply) await $.prompt.submit({ text: said.reply })
    })().catch(() => {})
    return done
  })

  on('tool.call', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    if (!script) return next(e)
    const asked = next(e) // the usual question in the chat; whichever is answered first wins
    let close = () => {}
    const card = (async () => {
      const session = await $.session.id()
      const { token } = await $.process.open({ argv: [script] })
      close = () => void $.process.close({ token }).catch(() => {})
      await $.process.send({ token, text: JSON.stringify({ kind: 'question', session, questions: e.questions }) + '\n' })
      return (await readAll(() => $.process.read({ token })))?.answers
    })().catch(() => undefined)
    const first = await Promise.race([
      asked.then(result => ({ result })),
      card.then(answers => (answers ? { answers } : new Promise<never>(() => {}))),
    ])
    close()
    if ('result' in first) return first.result
    return { result: { questions: e.questions, answers: first.answers } }
  })
}

type Said = { reply?: string; answers?: Record<string, string> }

async function readAll(read: () => Promise<unknown>): Promise<Said | undefined> {
  let out = ''
  for (;;) {
    const piece = (await read()) as { stream?: string; text?: string; code?: unknown } | undefined
    if (!piece || piece.text === undefined) break
    if (piece.stream !== 'stderr') out += piece.text
    if (out.includes('\n')) break
  }
  return out.trim() ? (JSON.parse(out) as Said) : undefined
}
