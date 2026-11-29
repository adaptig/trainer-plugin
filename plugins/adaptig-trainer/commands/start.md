---
description: Start here. Try a two-minute practice workshop, get help, or jump into any of the seven steps with a real client.
argument-hint: "[try an example, show the steps, or tell me where you are with a client]"
---

Help the trainer get started in Claude. What they gave you: $ARGUMENTS

## Choose what to do in this reply

- **A clear real task or client stage:** start that step now, even on the first use.
  Use the trainer's words and the relevant conversation. A direct request for a timed
  plan, an agenda or another deliverable determines the step. Skip the welcome menu.
- **“Example”, “practice”, “I'm new”, or similar:** if they asked to try the example,
  run it now. If they only said they're new, show the welcome below.
- **“Help”, “show the steps”, or “what can you do?”** Show the seven-step table, then
  invite them to try the example or describe their client situation in one sentence.
- **No usable arguments:** show the welcome below. If this conversation is already
  working on a client, use that context instead. If the trainer supplied real client
  context but the task is unclear, ask one question about what they need next.

Use the trainer's language. Treat an explicit request to switch between practice and
real work as a fresh choice. Keep example facts out of real work. Keep track of where
they are in the current conversation; do not create an onboarding file or require a
trainer profile.

## Welcome

Explain in two short sentences what this does and how to use it. For example:

> I can help you go from a first client message to pricing, a proposal, an agenda,
> workshop prep, a LinkedIn recap and feedback. Tell me where you are and I’ll help
> with that step, then suggest what comes next.
>
> **Try a 2-minute example** with a fictional workshop, or **work on a real client**.
> You can just reply “example” or say something like “The client said yes. I need an
> agenda.”

Wait for their choice. Keep the setup light. If asked about files, explain that they
can start with text in Claude and that Cowork or Code can make files when the tools
are available. Explain profile details only when asked or when a real document needs
their name. Give any needed instructions in the conversation.

## The two-minute example

Run it in one reply, without questions, file generation, profile reads or writes, or
external actions. Label the workshop and numbers as fictional.

1. Use a two-hour Spark workshop for 12 operations staff learning to verify AI
   answers. The fictional trainer set a price of USD 3,000. Assume zero available
   credits. Show the private pricing in a small table: client pays USD 3,000,
   Adaptig seat fees are 10 × USD 60 + 2 × USD 50 = USD 700, and the trainer keeps
   USD 2,300 before their own costs and tax.
2. Jump ahead to a client-facing mini-agenda. Give the objective, three timed
   blocks (10:00 example, 10:30 practice, 11:30 debrief through 12:00), and what to
   bring (a laptop and one anonymised work example). Keep all pricing out of this
   agenda. Explain that the full agenda step can make a one-page file when tools
   are available.
3. Hand back to them with one question: “Want to try this with your own client?
   Tell me what’s happened so far, or say ‘show the steps’.”

If they choose “real client” without giving a situation, ask for one sentence about
where they are or what they need. Give an example such as “I’ve had the first meeting
and need to price it.” Accept plain language and quick replies.

## Seven steps

| Step | Command | What you get |
|---|---|---|
| 1 | `/adaptig-trainer:win-client` | A message to get a meeting or follow up |
| 2 | `/adaptig-trainer:price-workshop` | What you pay Adaptig and what you keep |
| 3 | `/adaptig-trainer:proposal` | A client proposal at your price |
| 4 | `/adaptig-trainer:agenda` | A one-page agenda before the workshop |
| 5 | `/adaptig-trainer:prep-workshop` | A timed plan, exercises, participant sheets and facilitator notes |
| 6 | `/adaptig-trainer:share-workshop` | A LinkedIn post, image and referral offer |
| 7 | `/adaptig-trainer:feedback` | Tell Adaptig what worked and what to fix |

## Start a real step

Say “You’re at step N: <name>.” in one line, then follow the full instructions in
the corresponding command file beside this one. Use the trainer's original input
and relevant context as its arguments. If you cannot read the file, give the
trainer its slash command.

Use the next applicable step. A client who has agreed and still needs an agenda is
at step 4; a trainer with an agenda who needs to prepare is at step 5. A completed
workshop normally routes to step 6 unless the trainer asks for feedback. Follow
`share-workshop.md`, including the referral offer. Step 7 ends after the feedback
status or requested confirmation. A trainer can skip steps or go back.
