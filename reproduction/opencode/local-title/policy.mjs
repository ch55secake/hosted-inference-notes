// Explicit opt-in at one directory. No user text is needed to compute a name.
import { createHash } from "node:crypto"
import { isAbsolute } from "node:path"

export function enabled(options, directory) {
  return options?.localTitle === true &&
    typeof directory === "string" && isAbsolute(directory) &&
    options?.directory === directory
}

export function localTitle(sessionID) {
  if (typeof sessionID !== "string" || !/^[A-Za-z0-9_-]{1,256}$/.test(sessionID)) return
  const id = createHash("sha256").update(sessionID, "utf8").digest("hex")
  return "Local " + id.slice(0, 10)
}

export async function nameSession(event, getSession, location, options) {
  try {
    if (!enabled(options, location?.directory) || event.result !== undefined) return
    const sessionID = event.sessionID
    const title = localTitle(sessionID)
    if (title === undefined) return
    const info = await getSession({ sessionID })
    if (!info || info.id !== sessionID || info.parentID !== undefined ||
        info.fork !== undefined || info.title !== undefined) return
    if (typeof location.project?.id !== "string" || location.project.id !== info.projectID ||
        info.location?.directory !== location.directory ||
        info.location.workspaceID !== location.workspaceID) return
    if (event.result === undefined && event.sessionID === sessionID) event.result = title
  } catch {
    // Leave the host's behavior intact if a session is unavailable.
  }
}
