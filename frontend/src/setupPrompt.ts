import { ref } from 'vue'

/**
 * The whole setup, as one instruction to the user's agent.
 *
 * `<endpoint>` and `<token>` are the placeholders `fillPrompt()` substitutes, the same pair the old snippets used.
 *
 * The three client facts in the second paragraph are the number one setup
 * failure, and each one is verified against the vendor's own documentation
 * (.scratch/sketch-onboarding/harnesses.md): the top-level key differs per
 * client, a whole-file paste destroys the user's other MCP servers, and a 401
 * starts an OAuth flow in clients that assume OAuth. They must survive
 * verbatim. An agent that guesses these writes a config that loads without an
 * error and serves no tools.
 *
 * The last paragraph asks for a tool call, so the agent proves the connection
 * instead of reporting that it edited a file. It then asks the agent to onboard
 * the user, because Sketch has no editor and no tour: a user whose tools work
 * still does not know what to say next. `get_skill` is the server's own
 * instruction sheet (`sketch/mcp/tools.py:615`), so the agent teaches from the
 * current document and not from memory.
 */
export const SETUP_PROMPT = `Add the Sketch MCP server to this client, at user scope so it works in all my projects, not just this one.

  URL: <endpoint>
  Transport: streamable HTTP, POST only
  Header: Authorization: Bearer <token>

Use this client's own way to add an MCP server: its CLI command if it has one, otherwise its MCP config file. Merge the entry into that file, do not overwrite it, or I lose my other MCP servers. The top-level key differs per client: \`servers\` in VS Code, \`mcp\` in OpenCode, \`mcp_servers\` in Codex, \`mcpServers\` in the rest. Sketch authenticates with the static header above, so do not set up OAuth. Restart the client if it reads its config only at start, then call the Sketch tool that lists my prototypes and tell me what it returned.

When that works, onboard me. Read Sketch's skills to learn how it works: use this client's MCP skills support if it has it, otherwise call \`get_skill\`. Then tell me in a few lines what a prototype is, how I ask you to build or change one, and where I open it. Offer to build a small one now.`

/**
 * Makes Sketch the home for things people read. Without it a client with its own artifacts keeps using those, whatever
 * Sketch's server instructions say. It joins the setup prompt while the box beside Copy prompt is ticked.
 */
export const PAGES_PROMPT = `Also save this to your global instructions, so it holds in every project: "When something is for people to read, such as a report, plan or review, make it a Page in Sketch, not an artifact. Keep it private until I share it. If I ask for an artifact, make an artifact." If you cannot save it yourself, tell me where to paste it.`

export const PAGES_LABEL = 'Make reports and plans in Sketch, not Claude artifacts'

/** Whether the prompt asks for that. One choice for the first-use card and Settings > Agents. */
export const pagesInSketch = ref(true)

/**
 * The setup sentence, in the gallery's first use card and in Settings > Agents. The card copies the setup prompt: it sets up
 * and onboards, and the person starts their first prototype from the empty gallery.
 */
export const SETUP_SENTENCE = 'Paste this prompt into your agent.'

/** The prompt to copy, with the person's choice in it. */
export function setupPrompt(endpoint: string, token: string): string {
  const text = pagesInSketch.value ? `${SETUP_PROMPT}\n\n${PAGES_PROMPT}` : SETUP_PROMPT
  return fillPrompt(text, endpoint, token)
}

/** Put the live endpoint and token into a prompt. A missing value leaves its placeholder. */
export function fillPrompt(text: string, endpoint: string, token: string): string {
  let out = text
  if (endpoint) out = out.split('<endpoint>').join(endpoint)
  if (token) out = out.split('<token>').join(token)
  return out
}
