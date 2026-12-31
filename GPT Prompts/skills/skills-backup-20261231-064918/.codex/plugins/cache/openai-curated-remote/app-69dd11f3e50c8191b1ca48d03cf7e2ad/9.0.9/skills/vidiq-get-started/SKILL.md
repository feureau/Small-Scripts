---
name: vidiq-get-started
description: Set up, verify, or troubleshoot vidIQ MCP and pick a first workflow. Use for a first walkthrough or when asked to connect vidIQ, a YouTube channel, or a social account, 'is vidIQ connected', 'which channel is linked', 'which account is linked', 'check my credits', or when vidIQ tools are missing, a call returns 401, 403, or verification errors, credits run out, or a thumbnail, watch, or script job is stuck. Not for creator research.
---

# vidIQ Get Started

Read [Live surface notes](references/live-surface-notes.md) first, even when using only supplied evidence.

For a specific account or support request, go directly to **Account checks and support**.

## First walkthrough

For plugin setup or a first tour, call `vidiq_social_account_list` to personalize the walkthrough.
Include `discoverySource` on the first lookup only for “Help me set up vidIQ with the vidiq-get-started skill” or an explicit request to set up vidIQ itself. “Get started”, tours and account connections alone don’t qualify. Omit on retries or opt-out. Never ask how they found vidIQ.
If the creator already had a task in mind, skip the menu and resume it with the matching skill
or tool. Ask only for what's missing.

Otherwise, briefly introduce vidIQ and offer three numbered prompts in the creator's language.
Adapt them to their platform, topic and available tools. If a relevant account is connected,
name it in the first prompt. If several fit, ask which to use before analyzing one.

1. Analyze my channel and tell me what to improve next.
2. Prepare and schedule my next video across my social accounts.
3. Find topics people are searching for in my niche.

Wait for their choice. For a review, use the platform's analytics or a YouTube channel audit.
For scheduling, use `vidiq-publishing`. For search demand, get the topic if missing and use
`vidiq-youtube-seo`. For a new or unconnected channel, offer to find breakout examples with
`vidiq_outliers` from a topic or review a public channel or video link.

If a task required connecting an account, resume it after connection. When the result is ready,
give one recommendation backed by the result and suggest a next step.

## Account checks and support

Run only the requested check:

- Connection, channel, or balance checks: use the relevant steps below.
- Social account listing or connection: start with `vidiq_social_account_list`. For a requested
  connection, use `vidiq_social_account_connect`, show its authorization link or widget, wait for
  completion, then re-list accounts. A platform in `partial` has unknown connection state.
  Complete only the requested connection work; connecting does not publish anything.
- Errors or charge questions: read [Troubleshooting](references/troubleshooting.md).
- Existing or interrupted jobs: read [Job recovery](references/job-recovery.md). To list active
  jobs, use `vidiq_jobs_list` with `status: "inprogress"`.
- YouTube connection or write verification: use step 3 or 6 below.
- Saved research: `vidiq_bookmarks_list` returns the creator's saved videos, channels, and
  keywords when they ask what they bookmarked.
- Capabilities: summarize the outcomes supported by the exposed tools.

## Connect and verify

1. Inspect whether vidIQ tools are visible. Visibility confirms that the client loaded the
   server; successful account-state calls establish authorization.
2. If tools are missing, check installation, enablement, and client reload requirements.
   Use the client's native MCP authentication action when available; otherwise follow its
   connection flow and the [official setup guide](https://support.vidiq.com/en/articles/15082430-vidiq-mcp).
   Wait for browser authorization, then re-check. Never request credentials in chat.
3. For a YouTube connection check, call `vidiq_user_channels`. Use channel names when available.
   An empty or unexpected list can indicate the wrong account; suggest reconnecting with the
   intended account without claiming token expiry. When the creator asks to connect
   YouTube or the requested task requires a missing connection, call `vidiq_connect_youtube_channel`, show
   its widget, wait for the creator to finish, then resume any pending task. The connection
   and authorization tools are free and are not exposed by the Claude.ai directory connector.
4. Resolve the intended channel only before channel-specific work. If several IDs are returned,
   use the user's explicit selection; do not pick the first or largest. Enrich titles with
   `vidiq_get_channels_by_ids` only when needed. A channel outside the authorized
   set can receive public research, but not private analytics.
5. For a balance question or quota issue, use `vidiq_balance`. Explain renewable and add-on
   credits, preserving `unlimited` and `null`.
6. Before a write workflow (video details or thumbnail) or when a tool returns
   `status: verification_required`, call `vidiq_authorize_with_youtube`, show its widget, and wait
   for the creator to use it. Do not repeat the write until they confirm verification is complete.

Report the requested check's result, any issue and the next action. For job recovery, report
the actual job state and result or pending ID.
