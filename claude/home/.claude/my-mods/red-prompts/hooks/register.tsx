import type { Register } from 'claude-code'

const MARK = '#E0475E'
const INK = '#F2697D'

// Draws your own sent messages in Gothic crimson.
// Images are left to Claude Code's built-in preview (the old inline copy is in register.tsx.bak-images).
export const register: Register = on => {
  on('ui.render', { component: 'UserMessage' }, async ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.origin.kind !== 'composer') {
      return next(e)
    }
    await next(e) // the prompt list beneath watches where your prompts are; its drawing isn't used
    const { Box, Text } = $.ui.resolve(e)
    return (
      <Box flexDirection="row" backgroundColor="userMessageBackground" paddingRight={1}>
        <Text color={MARK} bold>{'❯ '}</Text>
        <Text color={INK}>{e.props.text}</Text>
      </Box>
    )
  })
}
