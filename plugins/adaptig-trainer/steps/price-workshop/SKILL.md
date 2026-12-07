---
name: price-workshop
description: Step 3 of 10. Price a workshop. See what you pay Adaptig for the seats and what you keep at your price, as a table, with your own costs counted when you give them.
---

<!-- Generated from commands/price-workshop.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer wants to work out the money for a workshop. What they gave you: the trainer's message, and anything they attached.

Use the `adaptig-trainer:pricing-explainer` skill. Take the programme and the number of participants or sessions from the notes card of the discovery call (step 2) when the trainer has one; they do not need to retype it. Show a private margin table and a fee breakdown. For Spark, use the participant count, seat blocks and applicable Spark credits. For Shift or Shape, use the number and type of sessions, with session fees and no Spark credits. The fee page gives a fee for a two-hour Shift session and a one-hour Shape session only. For a session of any other length the fee is not known: leave the fee and every figure that depends on it as "ask Adaptig", unless the trainer gives a rate Adaptig confirmed to them for that length. Never pro-rate. If relevant inputs are missing, show one worked example and ask for them together. Use the saved currency if available. Ask for an exchange rate in two cases only: when the USD fees are converted to another currency for the margin, and when a cost of their own is in another currency than the price. The rate is always the trainer's: never look one up or suggest one. Until they give it, show that line as "needs your rate" and leave open the totals that depend on it.

When the trainer gives costs of their own, add the skill's third table, **After your own costs**: co-facilitators (how many, and what the trainer pays each), travel and venue for an in-person session (online only when the trainer names one), materials in either format, and the trainer's own hours of delivery (their share when the delivery is split) and preparation, to show what is left and what that is per hour. These figures are the trainer's; never suggest one, and ask once for any that are missing. Say in one line that the fee page has no line for the number of facilitators or for online or in person, so the fee is used as it stands, and that they should ask Adaptig if their agreement says otherwise.

The price is the trainer's own; never choose it for them. A fee they pay Adaptig never goes into anything a client reads.

When they have settled a price for a real client, end with: "Next: step 4, the proposal at that price: “Write the proposal”".
