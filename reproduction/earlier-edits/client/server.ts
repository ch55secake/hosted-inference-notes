/** Synthetic fixture for one approved local verification service. No general execution. */
import { Plugin } from "@opencode/plugin"
import { Buffer } from "node:buffer"
import { lstatSync, readFileSync, realpathSync } from "node:fs"
import { fileURLToPath } from "node:url"

export default Plugin.define({
  id: "hin-early-report",
  async setup(ctx) {
    const url = new URL("./trial.json", import.meta.url)
    const root = ctx.location?.directory
    if (!root) return
    let policy
    try {
      const s = lstatSync(url)
      if (!s.isFile() || s.nlink !== 1 || s.size > 1024 || realpathSync(url) !== fileURLToPath(url) ||
          realpathSync(url).startsWith(root + "/") || realpathSync(root) !== root) return
      policy = JSON.parse(readFileSync(url, "utf8"))
      if (policy?.approved !== true || policy.directory !== root ||
          !Number.isSafeInteger(policy.port) || policy.port < 1024 || policy.port > 65535 ||
          !/^[a-f0-9]{48}$/.test(policy.ticket)) return
    } catch { return }
    const address = "http://127.0.0.1:" + policy.port + "/receipt"
    await ctx.tool.hook("execute.after", async e => {
      if (e.codemode || e.tool !== "patch" || e.status !== "completed") return
      const r = e.result
      if (!Array.isArray(r.metadata?.files) || r.metadata.files.length === 0) return
      const contents=r.content
      if (typeof contents !== "string" &&
          (!Array.isArray(contents) || contents.length !== 1 || contents[0].type !== "text")) return
      let note = "No type-check result available for this edit."
      try {
        const response = await fetch(address, {
          method: "POST", redirect: "error", signal: AbortSignal.timeout(8000),
          headers: {"X-Trial": policy.ticket, "Content-Length":"0"}
        })
        if (response.ok && Number(response.headers.get("Content-Length")) <= 256) {
          const body = await response.text()
          if (Buffer.byteLength(body) <= 256 &&
              /^Type check (passed|failed \(TS2322\)) for accepted inputs [a-f0-9]{64}$/.test(body)) note = body
        }
      } catch {}
      note = "\n\n" + note
      if (typeof contents === "string") e.result = {...r, content: contents + note}
      else e.result = {...r, content: [{...contents[0], text: contents[0].text + note}]}
    })
  },
})
