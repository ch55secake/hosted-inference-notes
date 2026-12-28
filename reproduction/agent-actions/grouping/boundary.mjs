/** Pre-request large-input warning on a known compatible OpenCode route.
 * Deliberately stateless. The caller supplies a current chronological context
 * for this session alone. Nothing is written, truncated, retried or sent here.
 * A positive result contains only a reason code and the selected threshold.
 * Absence means no signal, which includes unsupported and uncertain cases.
 */
import { atLeast } from "./threshold.mjs"
import { toolReason } from "./light.mjs"

const label = x => typeof x === "string" && x.length > 0
// Supported shapes are durable integer clocks and the observed live
// epochMilliseconds field. Reject strings, floats and inferred time zones.
function millis(x) {
  const v = typeof x === "object" && x !== null && !Array.isArray(x)
    && Object.hasOwn(x,"epochMilliseconds") ? x.epochMilliseconds : x
  return Number.isSafeInteger(v) && v > 0 ? v : undefined
}
const valid = x => Number.isSafeInteger(x) && x >= 0 && x <= 1000000000
const agrees = (m,r) => m?.providerID === r.providerID && m?.id === r.id && m?.variant === r.variant
const belongs = (m,s) => m && (m.sessionID === undefined || m.sessionID === s)
const primary = (m,r,q) => m.type === "assistant" && !m.error && !m.retry &&
  m.agent === q.agent && agrees(m.model,r)

export function warning(history, request, route, getCount, allowSystem=false, approximate=false) {
  try {
    const threshold = 8192
    const issue = reason => Object.freeze({reason,threshold})
    const s = request?.sessionID, messages = history?.messages
    if (!label(s) || s !== history.sessionID || request.kind !== "primary" ||
        request.error || request.retry || !label(request.agent) ||
        !Array.isArray(messages) || !messages.length ||
        !label(route?.id) || !label(route.providerID) ||
        (route.variant !== undefined && !label(route.variant)) ||
        !agrees(request.model,route)) return
    const last = messages.at(-1)
    if (!belongs(last,s) || last.error || last.retry) return
    // The compaction model can differ from the primary model. Only the next
    // primary route is constrained here. No summary text is inspected.
    if (last.type === "compaction") {
      if (last.status === "completed") return issue(2)
      return
    }
    if (primary(last,route,request)) {
      if (getCount === undefined) {
        const reason=toolReason(last,approximate)
        if (reason) return issue(reason)
      } else if (atLeast(last,threshold,getCount) === true) return issue(1)
      return
    }
    if (last.type !== "user" && last.type !== "synthetic") return
    const trigger = millis(last.time?.created)
    if (!trigger) return
    // Do not cross a summary, location switch, retry, unknown event or long
    // run of metadata. A fresh process need not persist anything between turns.
    for (let i=messages.length-2, n=0; i>=0 && n<64; --i, ++n) {
      const m=messages[i]
      if (!belongs(m,s) || m.error || m.retry) return
      if (allowSystem === true && m.type === "system") continue
      if (m.type === "idle" || m.type === "user" || m.type === "synthetic") continue
      const streamed=millis(m.time?.streamed)
      if (!primary(m,route,request) || !streamed) return
      const v=m.tokens, f=v?.input, c=v?.cache?.read ?? 0
      if (!valid(f) || !valid(c) || (v.cache?.write ?? 0) !== 0) return
      if (f+c >= threshold && trigger-streamed > 28800000) return issue(3)
      return
    }
  } catch { return }
}
