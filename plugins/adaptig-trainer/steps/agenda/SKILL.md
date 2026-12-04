---
name: agenda
description: Step 6 of 10. A pre-workshop agenda. One page the client reads before the day; what happens, when, and what to bring.
---

<!-- Generated from commands/agenda.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer wants a pre-workshop agenda for a client who has said yes. What they gave you: the trainer's message, and anything they attached.

Use the `adaptig-trainer:explainer-one-pager` skill to make one A4 page for the client and their participants. It is an agenda, not an explainer:

- **Content.** The workshop title; date, time and place, or "online", when the trainer gave them; who it is for; three to five things participants will be able to do; the day at a glance (four to six blocks, each with its time and one line on what happens); what to bring or set up beforehand (laptop, the AI tool account they will use, one real task or document to work on, anonymised); and the trainer's name and contact details.
- **Sources.** Take it from the agreed proposal, the brief, the notes card of the discovery call (step 2), or an existing timed plan in this conversation. Skip the skill's research step: nothing here needs a web search. Never invent a date, a room, a tool or a promise the proposal does not make. When no length was given, use the standard format from the `programme-formats.md` reference the skill links to (a Spark is four hours) and say so in the chat.
- **No prices.** Fees and terms belong in the proposal, not on the agenda.
- **The trainer's details** come from their saved details (the `trainer-details.md` reference the skill links to); if they are not saved, ask at the end of the reply, with any other question.
- **Language.** The client's language (the `languages.md` reference the skill links to); put the tag in the template's `{{LANG}}` slot.

Give the agenda text in the chat first, then the checked PDF (or the HTML when no browser works). The blocks and times here are the starting point for step 7.

End with: "Next: step 7, prepare the workshop: “Prepare the workshop”".
