---
name: win-client
description: Step 1 of 10. Win a client. Get the meeting through people you know, or follow up when a client goes quiet.
---

<!-- Generated from commands/win-client.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer wants to win a client. What they gave you: the trainer's message, and anything they attached.

Work out where they are, from what they gave you. Ask one short question only if you cannot tell:

1. **No meeting yet.** Use the `adaptig-trainer:warm-outreach` skill to write the message that gets the meeting: through someone who already knows them, with one clear ask. When the message is about training, present the workshop as a first step in one sentence: Spark for everyone, then Shift for a few champions and Shape for the leaders. Never the whole catalogue.
2. **A meeting is booked.** That is step 2: prepare the discovery call with “Prepare my discovery call”, and record the call.
3. **Had the meeting, or have a brief.** That is the next steps' work. If the call notes are not yet a notes card, make it in step 2 first. If they have not set their price, go to step 3 with the `adaptig-trainer:pricing-explainer` skill. If they have, write the proposal with the `adaptig-trainer:workshop-proposal` skill (step 4). Never invent a price.
4. **The client went quiet after a proposal.** Use the `adaptig-trainer:warm-outreach` skill to write a short follow-up.

For meeting or follow-up copy, give the message and any gaps. When the message asks for a meeting, end with: "When the meeting is booked: step 2, prepare the discovery call: “Prepare my discovery call”". After discovery with no
client fee, label the pricing table **Private to the trainer** and keep it out of any
client copy. Once the trainer has set the fee, point to step 4 only if the proposal
still needs writing. If you just drafted it, follow the proposal handoff: step 5 to
present it, and step 6 after the client says yes. After a nudge on a proposal already sent, wait for a reply.

Write in the trainer's voice, in the client's language (the `languages.md` reference the skill links to). Outreach goes out from the trainer's own account, so it needs no saved details. If they ask for slides or a pitch deck for a client, that is “Make the client deck”. If they ask for a contract, that is “Write the contract”, once the client has said yes.
