---
name: share-workshop
description: Step 9 of 10. Share a workshop. A LinkedIn post with an image to upload, before or after it, a referral ask while the client is still happy, and the follow-up that opens Shift or Shape.
---

<!-- Generated from commands/share-workshop.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer wants to share a workshop. What they gave you: the trainer's message, and anything they attached.

1. Use the `adaptig-trainer:linkedin-workshop-post` skill. Give the post text in the chat first, ready to paste: an announcement or interest check before the workshop, or a recap with one real moment after it. Then make the image to upload with it (a PNG), as the skill describes. Use only facts the trainer gave you; never name the client or participants without the trainer saying they agreed. A score or a comment from the survey or the client report goes in a public post only when the trainer says the client agreed; without that, write the post without it and ask, as the skill describes. A participant's comment never with their name, and only under the skill's quote rules.
2. If the workshop has already run, offer a short referral message to the person who hired them, and write it with the `adaptig-trainer:warm-outreach` skill if they want it.
3. If the workshop has already run, also write the next step with this client: a short follow-up to the person who hired them, written with the `adaptig-trainer:warm-outreach` skill and following its `next-programme.md` reference. If a client report was made for this workshop (step 8, “Write the client report”), start from its private note and its results. Ask one question if they have not said: "What did you see: a few people clearly ahead, leaders asking about rules and direction, other teams asking for the workshop, or none of these yet?" Then follow that page's table: Shift, Shape, both, more Spark workshops for the other teams, or only the 30-day check-in when there is no sign yet. Never offer the programme the same team has just finished or already has, never one that is in a proposal they already have, and never one the client declined; more Spark for other teams that asked is fine. Put no price in it. If the client wants a proposal for Shift or Shape, that is step 3 and step 4 again.

Write in the language the trainer wants for this post (the `languages.md` reference the skill links to); offer "English or Traditional Chinese (Hong Kong)?" when it is unclear.

The trainer posts and sends; you only write. End with: "Last step, step 10: tell Adaptig what worked and what to fix: “Send feedback to Adaptig”".
