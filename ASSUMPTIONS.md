# Assumptions

Everything below is something the brief didn't spell out, where I had to
pick an interpretation. Grouped by area, roughly in the order I hit them.

## Data model

- **Applicant vs. Application are separate tables.** The brief lists what the
  *form* captures (name, email, resume, cover letter, job applied to), but
  doesn't say whether one person applying to two jobs — or re-applying later
  — should be one row or two. I split "the person" (`Applicant`, deduplicated
  by email) from "one submission" (`Application`, tied to exactly one job),
  because the alternative (one flat table) can't represent someone applying
  to both the engineering and sales roles without either duplicating their
  contact info or losing one of the applications. The seed data includes one
  person with two applications to demonstrate this isn't theoretical.
- **Email is the dedup key for an applicant.** No login system means there's
  no authenticated identity to dedupe on; email is the only field in the form
  that's realistically unique per person. Two people sharing an email (e.g. a
  shared family address) would incorrectly merge — acceptable for this scope.
- **Notes and tags attach to the Application, not the Applicant**, even
  though the brief's wording says "leave internal notes on an applicant."
  I read that as describing the *feature* in user terms, not the schema. If
  Devika (in the seed data) is "strong-fit" for engineering but a maybe for
  sales, that's a judgment about one specific application, not about her as
  a person — attaching notes/tags at the applicant level would force the
  same note to apply to every job she's ever applied for.
- **Stage pipelines are scoped by `Job.track` (a free-text string), not by
  individual job.** The brief's own example — "software vs. sales" — reads
  as categories of jobs sharing a pipeline, not every job needing a bespoke
  one. `track` is a plain string column rather than an enum so Loagma can
  introduce a new track (e.g. "design") by inserting `Stage` rows, with no
  code change or migration.
- **Two tracks seeded**: `engineering` (Applied → Reviewing → Take-Home →
  Technical Interview → Offer → Hired/Rejected) and `sales` (Applied →
  Reviewing → Phone Screen → Final Interview → Offer → Hired/Rejected).
  These are illustrative, not prescriptive — an admin would presumably want
  to edit stage names/order themselves eventually, but a stage-pipeline
  *editor* felt like exactly the kind of fourth/fifth feature the brief asks
  me to skip in favor of building three well.
- **Stage history is append-only and never deleted**, including the implicit
  first "Applied" entry (shown from `applied_at`, not duplicated into the
  history table). Moving an application back to an earlier stage is allowed
  (e.g. correcting a mis-click) and is itself logged as a move, not treated
  as an error.

## Resume handling

- **No real file upload UI** — the brief's "what NOT to build" list doesn't
  mention this, but building a public-facing submission form wasn't actually
  asked for ("stems from the public applications page Loagma already has");
  only the *admin* side was in scope. Resumes are seeded as plain `.txt`
  placeholder files in `app/static/resumes/`, served through a
  `/resume/{application_id}` download route. In a real version these would
  be uploaded PDFs/docs; swapping the storage backend wouldn't touch the
  data model, since `Application.resume_filename` already treats the file as
  an opaque reference.

## Scope cuts (explicitly, so it's clear what I left out and why)

- **No bulk actions** (e.g. tag/move multiple applications at once). Single-
  application actions cover the core workflow; bulk actions are a natural
  "if there were more time" addition (see the demo video).
- **No stage-pipeline editor, no job creator UI.** Jobs and stages are
  seeded, not admin-editable in this version — editing *data about
  applicants* (notes, tags, stage) was the priority over editing
  *configuration* (what stages exist).
- **No email notifications**, per the brief's own instruction to skip this
  — there's nowhere in the UI that claims to send one.
- **No tests**, per the brief's instruction to skip this.
- **Search is name/email only**, not full-text across cover letters — the
  brief's "filtering and search" example didn't specify depth, and
  name/email search covers the obvious "find this person" use case without
  needing a search index for a small applicant table.

## Bug found while recording the demo

- **Clearing one filter while using another threw a 422.** The filter form
  submits `job_id`, `stage_id`, and `tag_id` together from one `<form>`, so
  an unselected `<select>` sends `job_id=` (empty string) rather than
  omitting the param. Declaring those params as `int | None` made FastAPI
  reject the empty string instead of treating it as "no filter" — so
  searching by name alone, or clearing one dropdown while another still had
  a value, 500'd. Fixed by accepting them as strings and coercing `""` to
  `None` before querying (see `_parse_id` in `app/main.py`).

## Admin identity

- **Single hardcoded admin** ("Hiring Team"), shown in the top bar and
  recorded as the actor on every note/stage-change, per the brief's explicit
  instruction to skip login/signup. If multiple real hiring-team members
  needed distinct attribution (not just "Hiring Team" on everything), that
  would be the natural next step after auth exists.
