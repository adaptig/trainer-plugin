---
name: client-report
description: Step 8 of 10. Write the client report. After the workshop, a one-page report in Adaptig's brand from your survey results, with the number of answers beside every score, and a private note to you on the next step.
---

<!-- Generated from commands/client-report.md by tools/build_steps.py. Do not edit. -->

**This step is running in ChatGPT, Codex or Microsoft 365 Copilot.** Slash commands do
not exist here: each step is a skill of this plugin with the same name (`start`, `win-client`,
`discovery-call`, `price-workshop`, `proposal`, `client-deck`, `contract`, `agenda`,
`prep-workshop`, `client-report`, `share-workshop`, `feedback`). When you tell the trainer what
to do next, give them the words in quotation marks to type. Where the text says Claude, Cowork
or Code, it means the assistant and app the trainer is using now. Make a file only when this
app has the tools for it; otherwise give the text in the chat.

The trainer wants a client report from survey results. What they gave you: the trainer's message, and anything they attached.

Use the `adaptig-trainer:survey-report` skill to turn the survey results the trainer gives you into a short report for the client: one page in the brand.

- **Only their results.** Work from the export or the pasted results in this conversation, for one workshop or for several workshops of the same client. Ask once for the results when there are none, and once for the number of participants when it is missing. Do not write a report from an impression of the day, and never invent a number, a quote or a result.
- **Count first.** Count the responses and the answers to each question before you write. Put the number of answers beside every score: the number of answers to that question, not the number of responses to the survey. It must be a count the results themselves show for that question; "required" proves nothing. A score without that count is left out. Call them responses. Give a response rate, or a number of people, only when the trainer gave the number of participants and confirmed one answer per person, and never a rate over 100%: ask instead. Say plainly when the group is small.
- **What participants said.** Quotes as they were written, with no name. Quote only from a workshop in which at least five distinct respondents answered (and only from a question at least five of them answered), shown by an identifier in the results that stays the same each time one person answers (a participant ID, an email address or a login; never a response ID, a row number or a timestamp) or confirmed by the trainer as one answer per person, unless those participants agreed to be quoted. Leave out a quote whose own words would let the client work out who wrote it, and give its theme instead, a theme too only from a workshop with at least five different people and a question at least five of them answered. A theme that still points to who wrote it (the same incident, role, place or project) is left out too. Take a name out of a quote, and never name a participant in the report or in any file the client can open.
- **Report text first.** Give the report in the chat first, with the working for every figure. Then make the file: a checked one-page PDF in the brand, or the HTML when no browser works.
- **One recommendation.** For the client, from these results, with no price and no promised outcome. When no result in the report can carry a recommendation, there is none: delete the recommendation box and say so in the chat.
- **A private note.** After the report, in the chat only: what the results point to as the next step with this client (the `next-programme.md` reference in the `warm-outreach` skill), how to hand the report over, and what to be ready for. It never goes in the report.
- **Language.** The client's language (the `languages.md` reference the skill links to).
- **Not a report.** A flyer or a handout is the `adaptig-trainer:explainer-one-pager` skill. Say so and make that instead.

The trainer reads every response, checks the report and sends it; you only write it. End with: "Next: step 9, share the workshop and send the follow-up: “Share the workshop”".
