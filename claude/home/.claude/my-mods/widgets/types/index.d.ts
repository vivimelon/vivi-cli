/** What was clicked in one widget, by where the block sits in it ("0", "2.1"): ticked steps, or the option picked. */
export type Marks = Record<string, number[] | string>

declare module 'claude-code' {
  interface PluginState {
    widgets: { marks: Shaped<Record<string, Marks>>; playing: Shaped<string | null> }
  }
}
