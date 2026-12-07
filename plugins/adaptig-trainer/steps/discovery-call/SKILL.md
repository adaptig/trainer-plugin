---
name: discovery-call
description: Step 2 of 10. Prepare the discovery call. A short brief on the company before it, the questions to ask, a reminder to record it, and afterwards a recap and the notes card that every later step works from.
---

<!-- Generated from commands/discovery-call.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer has a first call with a client coming up, or has just had it. What they gave you: the trainer's message, and anything they attached.

Use the `adaptig-trainer:warm-outreach` skill and its `discovery-call.md` reference. Work out which of the two it is, from what they gave you. Ask one short question only if you cannot tell.

1. **Before the call: the prospect brief.** When the trainer names the company, look it up first and give a short prospect brief, as the reference describes: what the company does, its size, its sector, the AI tools it already uses, recent news, which Adaptig programme fits and why, and a few questions to ask. They can also give the name and role of the person they will meet. Give every fact with its source and the date. Write "not found" for anything you could not find, and never guess. Use public information only; about a person, only their public professional role. If this app cannot search the web, say so and ask the trainer to paste the text of the company's website or its LinkedIn page, then build the brief from that. With no company name, skip the brief.
2. **Before the call: the call plan.** Give it on one screen, in the chat: the opening line, six to eight questions in the order to ask them, what to listen for, what to find out before hanging up, and how to close with one next step and a date. Use the prospect brief and what the trainer told you about the client, and turn what is not known, each "not found" included, into a question to ask on the call. Never invent a fact about the client.
3. **Always say: record it.** In every call plan, tell the trainer to ask at the start whether they may record, to record the call when the client says yes, and to take notes either way. Give the sentence to say. Say why in one line: the recording and the notes are what the price, the proposal, the agenda and the workshop plan are built from.
4. **After the call: the recap.** When the trainer pastes or attaches a transcript or their notes, give the recap the reference describes: what the client needs, which programmes came up, any price that was said on the call, the open questions, and the next steps that were agreed, with who does each and by when. Quote a price exactly as it was said, with who said it; never add, convert, round or correct a price, and write "no price was said" when none was. Then draft the follow-up email in the trainer's own voice with the `adaptig-trainer:brand-voice` skill. It is a draft: the trainer sends it, and you never send anything.
5. **After the call: the notes card.** Then turn the same notes or transcript into the notes card the reference describes. Use only what the notes say, and list what is missing as questions to send the client. Tell the trainer to keep the card, the notes and the recording together, and to paste the card into each later step. Give the card alone only when the trainer asks for only the card.

Give no price for a client; a recap only quotes what was said on the call. If the client asks on the call, the trainer gives their own price, or says it comes in the proposal.

Write in the trainer's language. End a call plan with: "After the call, paste your notes or the transcript here and I'll write the recap, the follow-up email and the notes card." After the call, give the recap, the email draft and the notes card in one reply, unless the trainer asked for only the card. End a notes card with: "Next: step 3, price the workshop: “Price this workshop”".
