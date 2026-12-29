/** What `sketch/viewer.py` `closed_payload` puts on the page. Nothing in it says whether the prototype exists. */
export type ClosedBoot = {
  heading: string
  /** The owner's name, for someone who commented here before it was made private. Anyone else gets ''. */
  ask: string
  /** null for a signed-out visitor, whose page asks them to sign in. */
  me: { username: string; full_name: string; user_image: string } | null
  /** True when a work email could be the reason: this person has none confirmed, or GitHub names another. */
  offers_work_email: boolean
  /** '' signed out: that page sends nothing. */
  csrf_token: string
}
