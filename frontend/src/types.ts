/** The shapes `sketch.api` returns. One place, so screens agree on them. */

export interface SketchSession {
  user: string
  username: string
  full_name: string
  user_image: string
  /** `Upload` while an uploaded photo is the Avatar. `GitHub` before that, and after Remove (`sketch/profile.py`). */
  photo_source: 'GitHub' | 'Upload'
  has_token: boolean
  /**
   * When the agent last called /mcp with a good token. Null until it does.
   *
   * This is the connection signal, not `has_token`: `get_agent_token` mints a
   * token on read, so `has_token` turns true the moment a user opens Settings
   * (plan v2, step 1.5). Optional here because the server field is new; every
   * reader must survive an older reply.
   */
  last_used?: string | null
  /** The same instant as "2 minutes ago". Null until the agent connects. */
  last_used_pretty?: string | null
  /** Every agent app that used the token, most recent first. Optional for the same reason as `last_used`. */
  agents?: ConnectedAgent[]
  mcp_endpoint: string
  logout_url: string
  /** The work email they confirmed and its domain, or null (`sketch/organisation.py`). */
  organisation?: Organisation | null
  /** Work addresses GitHub names for them that no code has proved. Optional because the server field is new. */
  unproved_emails?: string[]
  /** How many prototypes are shared with it. Optional because the server field is new. */
  organisation_total?: number
  /** How many people are in it. Optional for the same reason. */
  organisation_members?: number
  /** The account menu offers Reports to a System Manager only. */
  is_system_manager?: boolean
}

export interface Organisation {
  email: string
  domain: string
}

/** One person in the member list. Named by their work email; the one they sign in with is never sent. */
export interface OrganisationMember {
  email: string
  username: string
  full_name: string
  user_image: string
  is_admin: boolean
  is_you: boolean
}

/** An address that was emailed the join link and has not joined yet. `sent` reads "2 days ago". */
export interface OrganisationInvite {
  email: string
  sent: string
}

/** Somebody taken out. `key` is what `add_back` takes. `full_name` is the address when their account is gone. */
export interface RemovedMember {
  key: string
  email: string
  username: string
  full_name: string
  user_image: string
  /** "2 days ago". */
  removed: string
}

/** One batch of a list, and how long the whole list is. */
export interface ListBatch<T> {
  rows: T[]
  total: number
}

/** `everyone` is the count before any search. */
export interface MemberBatch extends ListBatch<OrganisationMember> {
  everyone: number
}

/** What Settings → Organisation opens with. `sketch.organisation_people.overview`. */
export interface OrganisationOverview {
  domain: string
  /** "Frappe" for frappe.io. */
  name: string
  /** Every one the reader is in, this one too. */
  organisations: { domain: string; name: string }[]
  /** The join link, the same for everyone. */
  link: string
  is_admin: boolean
  /** How many admins it has. 0 until somebody takes the role. */
  admins: number
  members: MemberBatch
  /** Null for somebody who is not an admin. */
  invited: ListBatch<OrganisationInvite> | null
  removed: ListBatch<RemovedMember> | null
}

/** Where the reader stands with the organisation a join link names. `sketch.join.status`. */
export interface JoinStatus {
  state: 'member' | 'removed' | 'outside'
  domain: string
  name: string
  /** Where a member goes. */
  redirect: string
}

/** Who can open a prototype (`sketch/access.py`). The words for each are in `access.ts`. */
export type Access = 'invited' | 'domain' | 'link' | 'public'

/** Someone who made something new on a prototype. `sketch.badges.card`. */
export interface NewPerson {
  username: string
  /** Full name, or the username when there is none. */
  name: string
  /** `User.user_image`, or "" for a user who has none. */
  image: string
}

/**
 * What changed on a prototype since this person last looked: the pill on its gallery card (`PrototypeMarker.vue`).
 * Counts are what is still unseen. `by` is the first three people, `more` how many others.
 * `mention` is set when someone named this person in a comment they have not opened.
 * `invited` is set for an invited editor until they first open the prototype, and `adopted` while the owner's
 * making their variant the default is still unseen.
 */
export interface PrototypeNew {
  /** When the newest of it happened, as "2 hours ago". */
  ago: string
  variants: number
  comments: number
  by: NewPerson[]
  more: number
  mention: { by: NewPerson; thread: string } | null
  invited: { by: NewPerson } | null
  adopted: { label: string; by: NewPerson } | null
}

export interface Prototype {
  name: string
  title: string
  slug: string
  pin: string
  /** Made with `create_page`: something to read, not a design to click through. */
  is_page: boolean
  access: Access
  /** The organisation it is shared with, at the `domain` level. */
  access_domain?: string | null
  file_count: number
  /** Derived on the server. No field stores it (spec 2). */
  description: string
  modified: string
  updated: string
  /** Same-origin path the Viewer serves. The card links here. */
  viewer_path: string
  /** Absolute link that works for everyone `access` lets in. At the `link` level it carries the secret. */
  public_url: string
  /**
   * The card picture, one same-origin path per theme.
   *
   * Null until an agent has run `check` with `screenshot: true`. A theme is
   * absent when that capture failed, so a reader falls back to `light`.
   */
  thumbnail: PrototypeThumbnail | null
  /** Who it is shared with, oldest invite first. Empty on a shared card: that is the owner's to know. */
  editors?: SharePerson[]
  /** How many people like it: the owner's own count, kept while it is private. 0 on a row shared with the reader. */
  like_count?: number
  /** Null when nothing is new. Absent on rows the gallery does not draw for a person. */
  new?: PrototypeNew | null
  /** The newest paths the agent wrote since its last commit, newest last. Owned rows only (`list_prototypes`). */
  writing?: string[]
  /** False until the Prototype has a version: one the agent made over MCP and has not committed yet. Owned rows only. */
  committed?: boolean
  /**
   * Uncommitted or with pending writes, and a file write or agent tool call in the last 5 minutes: the agent is still
   * at it. Owned rows only.
   */
  building?: boolean
  /**
   * Uncommitted and no file write or agent tool call for 5 minutes. Stays until it is committed or deleted. Owned rows
   * only.
   */
  paused?: boolean
}

/** The first-use steps after the prompt is copied (`ConnectStatus.vue`). */
export type ConnectStep = 'Waiting' | 'Building' | 'Paused' | 'Arrival'

/** A person as the Share dialog and the shared cards draw them. */
export interface SharePerson {
  /** An address invited here whose person has not opened it yet. It is the name too, and there is no username. */
  email?: string
  username: string
  full_name: string
  /** `User.user_image`, or "" for a user who has none. */
  user_image: string
}

/** What the Share dialog draws. `sketch.api.share_info`, `invite_editor`, `remove_editor` and `set_access`. */
export interface ShareState {
  access: Access
  /** The domain the organisation level names. Null until the owner has confirmed a work email. */
  domain: string | null
  /** The address of the Viewer, for everyone `access` lets in. */
  public_url: string
  owner: SharePerson
  /** In the order they were invited. */
  editors: SharePerson[]
  /** People who commented and are not invited, first to comment first. `colleague` is true for one at `domain`. */
  commenters: { username: string; full_name: string; colleague: boolean }[]
}

/** A Prototype somebody invited you to edit (`sketch.api.shared_prototypes`), or one you only talked on (`conversations`). */
export interface SharedPrototype extends Prototype {
  owner: SharePerson
}

/** One batch of the organisation screen (`sketch.api.organisation_prototypes`). `total` and `owners` are before any filter. */
export interface OrganisationPage {
  items: SharedPrototype[]
  next: string | null
  total: number
  owners: PublicOwner[]
}

/**
 * One card on /feed: a public Prototype, and who wrote it.
 *
 * Not a `Prototype`. `sketch.api.public_prototypes` answers a different row
 * (`_public_row`): it names the owner, because the feed crosses users, and it
 * drops `pin` and `access`, because every row on it is public and the Pin
 * is a build detail. Nothing here may be written, so there is no `name`: the
 * document id is the owner's, and the address is `username` plus `slug`.
 */
export interface PublicPrototype {
  title: string
  /** The owner's handle. The first half of every Viewer address. */
  username: string
  /** The Avatar's fallback. It makes the initials when there is no image. */
  full_name: string
  /** `User.user_image`, or "" for a user who has none. */
  user_image: string
  slug: string
  file_count: number
  /** Derived on the server, like `Prototype.description`. */
  description: string
  modified: string
  updated: string
  viewer_path: string
  public_url: string
  thumbnail: PrototypeThumbnail | null
  /** The id `sketch.api.like` takes. */
  name: string
  /** How many people like it. */
  like_count: number
  /** Whether the reader likes it. Always false for a Guest. */
  liked: boolean
  /** The reader's own: the heart shows the count and cannot be pressed. */
  own: boolean
}

/** One batch of the feed. `next` is the cursor for the batch after it, or null at the end of the list. */
export interface PublicFeedPage {
  items: PublicPrototype[]
  next: string | null
}

/**
 * Somebody with Prototypes in a list, for its owner picker (`OwnerPicker.vue`). `count` is their true total on the
 * server, and `pages` how many of those are Pages.
 */
export interface PublicOwner {
  username: string
  full_name: string
  user_image: string
  count: number
  pages: number
}

/** See `Prototype.thumbnail`. Written by `sketch/thumbnails.py`. */
export interface PrototypeThumbnail {
  light?: string
  dark?: string
}

/** One row in the Files browser. `sketch.api.list_prototype_files`. */
export interface PrototypeFile {
  path: string
  /** Bytes on disk. */
  size: number
}

/** One file's source. `sketch.api.read_prototype_file`. */
export interface PrototypeFileSource extends PrototypeFile {
  content: string
  /** True when the file is longer than the server sends. */
  truncated: boolean
}

export interface PrototypeFileChange {
  path: string
  /** One of "added", "modified", "deleted". */
  action: string
}

export interface PrototypeVersion {
  name: string
  /** 1-based, per Prototype. */
  sequence: number
  /** The user prompt, stored verbatim. */
  prompt: string
  /** The invited editor whose agent made this version. Null for the owner's own. */
  author?: { username: string; full_name: string } | null
  summary: string
  changes: PrototypeFileChange[]
  files_added: number
  files_modified: number
  files_deleted: number
  creation: string
  created: string
  /**
   * What recorded the row: an agent request, a Restore, or the first tree.
   * A restore row reads differently in the history list.
   */
  kind: 'request' | 'restore' | 'created'
  /** On a restore row, the `sequence` it restored. Null on every other row. */
  restored_from: number | null
  /** On a restore row, who asked: the Sketch UI or the agent. Null otherwise. */
  source: 'App' | 'Agent' | null
  /**
   * False for a row recorded before the server kept snapshots. Such a row has
   * nothing to go back to, so it gets no Restore button.
   */
  restorable: boolean
}

/** The file counts a restore changes, dry run or not. */
export interface RestoreSummary {
  changes: PrototypeFileChange[]
  files_added: number
  files_modified: number
  files_deleted: number
}

/** `sketch.api.restore_version` with `dry_run: 1`. Nothing is written. */
export interface RestorePreview extends RestoreSummary {
  sequence: number
}

/**
 * `sketch.api.restore_version` with `dry_run: 0`.
 *
 * `recorded` is false when the tree already matched, and then no new version
 * exists, so `sequence` and `restored_from` may be absent.
 */
export interface RestoreResult extends RestoreSummary {
  recorded: boolean
  sequence?: number
  restored_from?: number
}

export interface AgentToken {
  token: string
  endpoint: string
  /** See `SketchSession.last_used`. Same field, same meaning. */
  last_used?: string | null
  /** See `SketchSession.last_used_pretty`. */
  last_used_pretty?: string | null
  /** See `SketchSession.agents`. */
  agents?: ConnectedAgent[]
}

/**
 * One agent app that used the token (`sketch.agents.rows`). `client` is the MCP `clientInfo.name` it sent; null for a
 * connection from before names were recorded. `agentClients.ts` turns it into a name and an icon.
 */
export interface ConnectedAgent {
  client: string | null
  last_used: string
  last_used_pretty: string
}

/** `sketch.api.delete_versions`, dry run or not. */
export interface PruneResult {
  deleted: number
  freed_bytes: number
}

/** `sketch.api.history_usage`: bytes the history takes, and the most it may take. */
export interface HistoryUsage {
  used_bytes: number
  cap_bytes: number
}

/** `sketch.api.delete_account_preview`: what deleting the account removes, and what of theirs stays elsewhere. */
export interface DeleteAccountPreview {
  username: string
  prototypes: number
  /** Of `prototypes`, how many are shared with someone, and with how many people in all. */
  shared_prototypes: number
  shared_people: number
  /** Their comments and replies on other people's prototypes. They stay, by "Deleted user". */
  comments_elsewhere: number
  /** Their variants on other people's prototypes, adopted ones too. They stay, by "Deleted user". */
  variants_elsewhere: number
}
