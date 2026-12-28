// OpenCode 2.6.7. Keep next to policy.mjs.
import { Plugin } from "@opencode/plugin"
import { enabled, nameSession } from "./policy.mjs"

export default Plugin.define({
  id: "hin-local-title",
  async setup(ctx) {
    if (!enabled(ctx.options, ctx.location.directory)) return
    await ctx.session.hook("title", async (event) => {
      await nameSession(event, (input: { sessionID: string }) => ctx.session.get(input), ctx.location, ctx.options)
    })
  },
})
