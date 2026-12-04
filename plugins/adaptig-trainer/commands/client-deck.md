---
description: Step 5 of 10. Make the client deck. A short deck in Adaptig's brand, tailored to this client from your call notes and your proposal, or from the company brief before a first meeting, to show in the meeting or send afterwards.
argument-hint: "[the client and the meeting, with your notes card, your proposal or the company brief]"
---

The trainer wants a deck for one client. What they gave you: $ARGUMENTS

Use the `adaptig-trainer:client-presentation` skill to make a short deck for this client: usually six slides, never more than eight.

- **Start from what exists.** Build it from the notes card of the discovery call (step 2) and the proposal (step 4) in this conversation, and from the trainer's saved details. Before the first meeting there are no call notes and no proposal yet: the prospect brief from step 2 is enough. That deck shows only facts that have a source, says nothing the brief marked "not found", and puts what the trainer does not know yet on the slide as a question for the client to answer in the meeting, never as a fact. Notes and questions for the trainer stay in the chat. Ask once for the notes, the proposal or the brief only when you have none of the three.
- **Tailored, not generic.** Every slide carries something this client said or agreed, or, before a first meeting, a sourced fact about them or a question for them. After the call, the problem is in their own words. Never invent a fact, a number, a quote or a result.
- **Slide text first.** Give every slide in the chat first: its title, the lines on it and one line to say. Then make the file: a checked PDF in the brand with one page for each slide, or the HTML when no browser works.
- **Price.** The proposal carries the price. Add a price slide only when the trainer asks for one, with only the price in the proposal, as it is written there, and never an Adaptig fee.
- **What comes next.** Unless the trainer says to leave it out, one slide shows where this leads: this offer first, then only the programmes that are not in this proposal, not already bought and not declined, each marked as not part of this offer (the `next-programme.md` reference in the `warm-outreach` skill). A proposal for Shift never shows Shift as what comes next, and a proposal for Shape never shows Shape. When nothing is left, drop the slide.
- **PowerPoint.** When the trainer needs a file they can edit, follow the skill's PowerPoint section. Never call the PDF a PowerPoint.
- **Language.** The client's language (the `languages.md` reference the skill links to).
- **Not a deck.** A flyer, a handout or a one-page summary is the `adaptig-trainer:explainer-one-pager` skill. Say so and make that instead.

The trainer presents and sends; you only make the deck. For a deck made from the prospect brief alone, before a first meeting, end with: "After the meeting, paste your notes or the transcript into step 2 for the recap and the notes card: `/adaptig-trainer:discovery-call`, then step 3, price it: `/adaptig-trainer:price-workshop`, and step 4, the proposal: `/adaptig-trainer:proposal`". For a deck made from the call notes before there is a proposal, end with: "Next, step 3, price it: `/adaptig-trainer:price-workshop`, then step 4, the proposal: `/adaptig-trainer:proposal`". For a deck made from an unpriced scope draft, end with: "Before the service agreement, step 3, price it: `/adaptig-trainer:price-workshop`, then step 4 again for the priced proposal: `/adaptig-trainer:proposal`". For a deck made from a priced proposal, end with: "Once they say yes: the service agreement, `/adaptig-trainer:contract`, then step 6, the agenda they read before the day: `/adaptig-trainer:agenda`".
