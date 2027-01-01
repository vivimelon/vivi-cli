/** The sound in the player: `at` is when it started (ms since 1970), or null while paused; `from` is where in the sound, in seconds. */
export type Playing = { path: string; from: number; at: number | null; run: number }

declare module 'claude-code' {
  interface PluginState {
    'file-cards': { playing: Shaped<Playing | null> }
  }
}
