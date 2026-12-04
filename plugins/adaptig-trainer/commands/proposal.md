---
description: Step 4 of 10. Write a workshop proposal. Turn your meeting notes or the client's brief into a proposal they can review, at your own price.
argument-hint: "[your notes, the client's brief, or an earlier proposal to revise]"
---

The trainer wants a proposal. What they gave you: $ARGUMENTS

Use the `adaptig-trainer:workshop-proposal` skill to turn their notes into a finished proposal the client can read.

- **Start from the call.** Work from the notes card, the notes or the transcript of the discovery call (step 2), and use the client's own words for the problem. If the trainer gave none and there was a call, ask for them once.
- **Text first.** Give the full proposal text in the chat before anything else.
- **One round of questions, at the end.** If the fee is missing, or material scope or trainer details are missing (the `trainer-details.md` reference the skill links to), ask for all of it in one message at the end of that reply, never one question at a time. Saved details are used without asking.
- **Language.** Write in the client's language (the `languages.md` reference the skill links to). When it is unclear, offer "English or Traditional Chinese (Hong Kong)? Any other language works too." in that same question.
- **What comes next.** Unless the trainer says to leave it out, end with Possible next steps: the later stages this offer does not include (Shift for a small group of champions, Shape for the leadership team), one line each, marked as not part of this offer and priced separately (the `next-programme.md` reference in the `warm-outreach` skill). Leave out a programme that is already in this offer, one the client already has, and one the client declined.
- **Price.** The price is the trainer's own; never invent one. If they want to know what they keep, use the `adaptig-trainer:pricing-explainer` skill; that fee never goes into the proposal.

If they give you an earlier proposal with changes, revise it and open with what changed.

When it is done, give the trainer the proposal, anything they still need to fill in, and the next step: "Next: step 5, the client deck to present it: `/adaptig-trainer:client-deck`. Once they say yes: the service agreement, `/adaptig-trainer:contract`, then step 6, the agenda they read before the day: `/adaptig-trainer:agenda`".

A contract is its own command. If they ask for one, point to `/adaptig-trainer:contract`; do not write contract terms into the proposal.
