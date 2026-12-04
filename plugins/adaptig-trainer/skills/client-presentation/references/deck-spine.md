# The client deck, slide by slide

What goes on each slide of a client deck and where it comes from. The
`client-presentation` skill reads this page. It holds no prices and no client names.

## The six slides

| # | Slide | What is on it | Where it comes from |
|---|---|---|---|
| 1 | Title | The client's name, what this is ("Workshop proposal"), a title of a few words about the change they want, one line on the programme and who it is for, and the trainer's name, role and the date | The proposal's heading and the trainer's details |
| 2 | What we heard | Their situation in their own words: up to three short points (why now, the problem, what is in the way) and one thing they said, with the speaker's role | The notes card: Why now, The problem, AI today, In the way |
| 3 | What your people will be able to do | Three or four outcomes, each starting with a verb | The proposal's outcomes |
| 4 | How the workshop runs | Four to six rows: the time, the block, what happens in it | The proposal's programme, or the agenda when there is one |
| 5 | Where this leads | This offer first, then only the programmes that are not in this proposal, not already bought and not declined, one plain sentence each | [next-programme.md](../../warm-outreach/references/next-programme.md) and the proposal's Possible next steps |
| 6 | Next step | One decision and one date, what the client does and what the trainer does, and how to reach the trainer | The notes card's Next step, the proposal's close and the trainer's details |

- Slide 2 is what makes the deck theirs. Use the words on the notes card, not a
  summary of them. Outcomes on slide 3 are what the workshop aims for, not a promise
  of a business result.
- Slide 5 lists only programmes that are not in this proposal, not already bought and
  not declined: a programme the proposal offers is this offer, never a later stage.
  When nothing is left, or the trainer asks, the slide is dropped. On it, a later
  stage is always "not part of this offer; priced separately if you want it".
- For a Shift or a Shape offer, slide 4 shows the sessions and their rhythm in place
  of the hours of a day.

## Slides to add when the trainer asks

Eight slides at most, with the six above.

| Slide | What is on it | Rule |
|---|---|---|
| What we need from you | What the client provides: the room, access to the tools, the list of participants, one person who coordinates | From the proposal. Nothing the proposal does not ask for. |
| Investment | The price lines of the proposal | Only on request, and only the price in the proposal, as written there. Never an Adaptig fee, a new figure or a converted currency. |
| Who I am | Two or three lines about the trainer | The trainer's own words. "Adaptig Certified Trainer" only when the trainer says they are certified. No invented credential or client. |

## Before there is a proposal

A deck for a first meeting uses slides 1, 2, 4, 5 and 6.

- The prospect brief of step 2 is enough to build it; call notes are not needed.
- Slide 2 holds only what the trainer knows, or what the prospect brief found with a
  source. Title it as something to check with them, such as "What I understand so far".
  What is not known yet is written on the slide as a question to the client, for them
  to answer in the meeting ("Who would take part?"), never as a fact, and nothing the
  brief marked "not found" is filled in. A note or a question for the trainer stays in
  the chat.
- Slide 4 shows how the workshop runs. With call notes, it uses the format, length and
  group size the call notes record as agreed. Where they record none, or before the call,
  it shows the standard programme from
  [programme-formats.md](../../brand-voice/references/programme-formats.md) and says that
  the plan for this client follows the call.
- Slide 3 is left out until the outcomes have been agreed.
- Slide 5 follows the same rule with the offer under discussion in place of the
  proposal: it lists only programmes that are not part of what the trainer is offering,
  not already bought and not declined, and is dropped when nothing is left.

## How much fits

| Part | Limit |
|---|---|
| Slide title | About eight words |
| Points | Four at most, each no longer than two lines on the slide |
| Table | Six rows at most. With two time zones in the first column, one zone on each line and four rows at most |
| Footer | One line: the trainer's name and the client's name |
| Quote | One, of one or two sentences |
| The whole deck | Three to eight slides |

A slide that holds more than this is taller than one page and the publisher refuses the
deck. Cut words or split the slide. Every cell and every long word wraps inside its
slide. The publisher checks each slide on its own, as it is printed: a deck with a
slide that is hidden or pushed off its page (on screen or only in print), with
something hidden on it, taller than one page, or with something wider than the slide or
a footer that does not fit its strip is refused, and the publisher's line names each one. A slide the deck does not
need is deleted, never hidden.

Fill the slots and do not restyle: the deck keeps the template's style block and its
links unchanged, with no style, style sheet or `style` attribute of its own, and every
element closed. The publisher compares the file with the shipped template and refuses
any difference.

## The line to say

For every slide, give the trainer one sentence to say aloud. It goes in the chat with
the slide text, never on the slide and never in the file.

## The slots in `deck.html`

| Slide | Slots |
|---|---|
| Every slide | `{{LANG}}`, `{{TITLE}}` (the file's title), `{{FOOT}}` (the trainer's name and the client's name, the same on each slide) |
| Title | `{{DECK_KIND}}`, `{{DECK_TITLE}}`, `{{DECK_ACCENT}}` (the last words of the title, in orange), `{{STANDFIRST}}`, `{{TRAINER_NAME}}`, `{{TRAINER_ROLE}}`, `{{CLIENT}}`, `{{DATE_LONG}}` |
| What we heard | `{{HEARD_EYEBROW}}`, `{{HEARD_TITLE}}`, `{{HEARD_1}}` to `{{HEARD_3}}`, `{{HEARD_QUOTE}}` (keep its `data-quote` mark where the template has it, on the `<p>` inside `<div class="quote">`; on any other element the mark is refused), `{{HEARD_QUOTE_WHO}}` |
| Outcomes | `{{OUTCOMES_EYEBROW}}`, `{{OUTCOMES_TITLE}}`, `{{OUTCOME_1}}` to `{{OUTCOME_4}}` |
| How it runs | `{{PROGRAMME_EYEBROW}}`, `{{PROGRAMME_TITLE}}`, `{{COL_1}}` to `{{COL_3}}`, `{{PROGRAMME_ROWS}}` (one `<tr>` with three `<td>` for each row) |
| Where this leads | `{{JOURNEY_EYEBROW}}`, `{{JOURNEY_TITLE}}`, `{{STAGE_1_WHEN}}`, `{{STAGE_1_NAME}}`, `{{STAGE_1_TEXT}}` and the same for stages 2 and 3, `{{JOURNEY_NOTE}}` |
| Next step | `{{NEXT_EYEBROW}}`, `{{NEXT_STEP}}`, `{{NEXT_1}}`, `{{NEXT_2}}`, `{{TRAINER_NAME}}`, `{{TRAINER_CONTACT}}` |

An added slide is a copy of the "Outcomes" slide (title and points) or of the "How it
runs" slide (title and table). Delete a list row, a quote box or a whole slide that has
nothing to hold. Never leave a slot in the file.
