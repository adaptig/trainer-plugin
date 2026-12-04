---
name: proposal
description: Step 4 of 10. Write a workshop proposal. Turn your meeting notes or the client's brief into a proposal they can review, at your own price.
---

<!-- Generated from commands/proposal.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer wants a proposal. What they gave you: the trainer's message, and anything they attached.

Use the `adaptig-trainer:workshop-proposal` skill to turn their notes into a finished proposal the client can read.

- **Start from the call.** Work from the notes card, the notes or the transcript of the discovery call (step 2), and use the client's own words for the problem. If the trainer gave none and there was a call, ask for them once.
- **Text first.** Give the full proposal text in the chat before anything else.
- **One round of questions, at the end.** If the fee is missing, or material scope or trainer details are missing (the `trainer-details.md` reference the skill links to), ask for all of it in one message at the end of that reply, never one question at a time. Saved details are used without asking.
- **Language.** Write in the client's language (the `languages.md` reference the skill links to). When it is unclear, offer "English or Traditional Chinese (Hong Kong)? Any other language works too." in that same question.
- **What comes next.** Unless the trainer says to leave it out, end with Possible next steps: the later stages this offer does not include (Shift for a small group of champions, Shape for the leadership team), one line each, marked as not part of this offer and priced separately (the `next-programme.md` reference in the `warm-outreach` skill). Leave out a programme that is already in this offer, one the client already has, and one the client declined.
- **Price.** The price is the trainer's own; never invent one. If they want to know what they keep, use the `adaptig-trainer:pricing-explainer` skill; that fee never goes into the proposal.

If they give you an earlier proposal with changes, revise it and open with what changed.

When it is done, give the trainer the proposal, anything they still need to fill in, and the next step: "Next: step 5, the client deck to present it: “Make the client deck”. Once they say yes: the service agreement, “Write the contract”, then step 6, the agenda they read before the day: “Make the agenda”".

A contract is its own command. If they ask for one, point to “Write the contract”; do not write contract terms into the proposal.
