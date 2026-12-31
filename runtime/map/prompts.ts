// What a person hands to their agent when the prototype has no variants, or no states, yet.
import { toast } from 'frappe-ui'
import { copyText } from '../shell/annotate'
import { boot } from './boot'

const PROMPTS = {
	variants: `Show me options in the Sketch prototype “${boot.title}” (slug: ${boot.slug}). Pick the part of it that most needs a decision, and build three or four options of it with <Variants>. Follow the variants skill.`,
	states: `Build the states of the screens in the Sketch prototype “${boot.title}” (slug: ${boot.slug}): first use, no results, loading and error, where a screen can have them. Declare them with useDemoState. Follow the variants skill.`,
}
export async function copyPrompt(what: keyof typeof PROMPTS) {
	if (await copyText(PROMPTS[what])) toast.success('Prompt copied', { description: 'Paste it to your agent.' })
	else toast.error('Could not copy to the clipboard')
}
