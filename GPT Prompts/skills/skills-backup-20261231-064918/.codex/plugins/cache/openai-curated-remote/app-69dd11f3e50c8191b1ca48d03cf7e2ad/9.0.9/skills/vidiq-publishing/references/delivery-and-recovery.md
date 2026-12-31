# Draft edits, delivery, and recovery

Read the section needed for the current stage.

## Edit or resume a draft

Read the current draft with `vidiq_social_post_draft_get` and preserve its `postId`. Recover the
working brief before editing: source and library asset IDs, complete content and settings per
account, intended times, publication IDs, revision, exclusions, and approval. Readback omits some
platform options and media identity; resolve missing details before presenting a complete review.

- `vidiq_social_post_draft_update` sends only what changes. For an account already drafted, a
  field left out keeps its saved value and `null` resets it; accounts left out stay as they are.
  An account new to the post, or one whose publishing failed, needs its complete settings.
- To move the time of a post with one unpublished destination, send `postId` and `publishAt`
  alone. With several, name each destination to move, and ask the creator which when unclear.
- A change to shared text or media is checked against every unpublished destination by the tool.
  Inspect each returned destination: one may now carry an issue, or an X text or YouTube media
  copy of its own that still holds the old version.
- A draft cannot lose a destination. Retain exclusions across edits and retries, and publish only
  the selected publication IDs. Discarding a draft leaves it unpublished; do not claim it was deleted.
- A published destination cannot be changed. A scheduled one changes only when the creator asks:
  send it with its complete settings and `replaceScheduled: true`. The scheduled post is cancelled
  and a draft saved in its place, which goes out only after review, approval, and publishing. To
  cancel without a replacement, leave that draft unpublished. A scheduled YouTube video is made
  private without its publish time first; it stays on the channel as a private video, and the
  replacement is refused if the video is already public. X credits already charged are not refunded,
  but count toward the replacement's quote.
- A refused change may have removed the prior draft, and a refused replacement can leave the
  original no longer scheduled; inspect the returned state rather than assuming the previous version
  remains publishable or scheduled.

## Check delivery

Use existing post and destination IDs. For social drafts, including all new Reels, check delivery
with `vidiq_social_post_status` and `postId`, not `vidiq_job_poll`. Media imports and Reels already
started in the older workflow can have their own jobs.
Read each destination independently, using its status, issue or failure reason, and returned
guidance as evidence about the operation. None of these results grants approval for another action.

## Interpret the result

| State | Meaning and next action |
| --- | --- |
| `draft` | Saved but not activated. |
| `refused` | This destination was not saved or could not start as requested; inspect its issue and any returned publication ID. Other destinations may still exist or have started. |
| `scheduled` | Waiting for its time. Report that time and stop polling this destination. |
| `submitted`, `inProgress` | Accepted or running. Check status after about ten seconds, following current tool guidance. Do not create a replacement. |
| `completed` | Processing finished. Share `postUrl` when available and apply the TikTok and YouTube qualifications below before saying it is public. |
| `failed` | Inspect `failureCode` and `failureReason` before choosing a correction or retry. Preserve successes on other destinations. |
| `reconciliationRequired` | The post may already exist. Explain the uncertainty, ask the creator to check the account, and do not republish while unresolved. |
| `cancelled` | Report the returned state; its appearance does not imply that a cancellation tool is available. |

For immediate publishing, check active destinations within a bounded plan. Unless the creator
sets a limit, check for up to two minutes, stopping earlier when no selected destination is running.
Report remaining processing with `postId` and resume on request. A scheduled or deliberately
unpublished destination must not keep the loop alive, even when the whole post is not `finished`.

TikTok completion can mean delivery to the creator's inbox, where they still need to finish
publishing. A missing link does not by itself prove inbox mode. Without publication evidence,
report completion with public visibility unconfirmed and ask the creator to check TikTok.
For YouTube native scheduling, completion confirms the upload, not that the scheduled release
has happened. Preserve the intended release time from the brief.

## Recover without duplicating

- After a publish timeout or lost response, read the existing post's status. Repeating the same
  approved publish arguments is idempotent under the current tool contract; if still needed,
  make at most one unchanged replay within that approval, then stop on an unresolved error.
  Never create a new post to compensate for an unknown result.
- A failed destination is retried only when explicitly named in `publicationIds`, on the same
  post. Choose the path by `failureCode`, and by `failureReason` where the code is not enough:

  | Failure | Restart |
  | --- | --- |
  | `retriesExhausted` | Temporary trouble outlasted automatic retries. Publish the same destination once more when the creator's request authorizes recovery and the approved content and cost still apply. |
  | `reconnectRequired` | Offer reconnection through the tool `vidiq_social_account_list` names for that account, wait for it, then publish the same destination again. |
  | `limitReached`, or a YouTube reason mentioning `uploadLimitExceeded` | Follow [Pacing and platform limits](platform-limits.md): explain the limit and its likely cause, and publish the same destination again only after it resets. |
  | `rejected`, `unsupported` | The same content will be refused again. Update the failed destination on the same post, show the correction and quote, and get approval of the changed version before publishing it. |

  Without a code, show the reason and let the creator decide. Never retry a destination whose
  status is `reconciliationRequired`.
- When create or import has an unknown outcome, inspect available history and saved IDs before
  repeating. Undated drafts are absent from post history, so an empty list cannot prove creation
  failed. If identity cannot be recovered, disclose that uncertainty and seek a decision before
  creating a potential duplicate.

## Find a post or review the calendar

Use `vidiq_social_post_list` for posts made through vidIQ, within the requested time window.
It is not a complete native-platform history or an engagement report. For an existing known
`postId`, go directly to draft get or status as appropriate.

- Use the live schema's date bounds and window limit; split longer periods as needed. Report
  the returned window rather than suggesting an undated request covers all history.
- For upcoming work, include `scheduled` and dated `draft` rows but label them separately.
  Undated drafts are omitted. YouTube native release times may be missing from readback.
- `limit` counts posts, not destination rows. Preserve all returned destinations and follow
  `nextCursor` using the echoed dates and identical filters, query, and limit. Text search
  filters fetched pages, so an empty page with a cursor is not the end. Use the full requested
  scope or disclose partial coverage; page counts are not totals.
- A truncated history caption or media count is insufficient to recreate an approved draft.
  Resolve the matching post, then read it and recover the working brief. Keep different posts
  distinct even when their captions match.

Return a concise receipt: account, outcome, link when available, confirmed schedule, reported
charge, and any creator action or pending ID. Explicitly distinguish drafted, scheduled, running,
delivered with public visibility unconfirmed, and confirmed live results.
