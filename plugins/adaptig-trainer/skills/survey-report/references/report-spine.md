# The client report, part by part

What goes in each part of a client report and where it comes from. The `survey-report`
skill reads this page. It holds no prices, no client names and no real results.

## The parts of the page

| # | Part | What is in it | Where it comes from |
|---|---|---|---|
| 1 | Heading | The client's name, "Workshop results", the date of the report, a title of a few words, and one sentence on which workshop this was and who took part | The conversation, the proposal or the agenda |
| 2 | Responses | How many responses there are, called "responses". "People answered" and the response rate of a workshop, with both numbers, only when the trainer gave its number of participants and confirmed one answer per person | Counted from the results; the participants and one answer per person from the trainer |
| 3 | Two scores at the top | The two scores that say most about the day, each with its question and its number of answers | The results |
| 4 | Scores | A table: the question as it was asked, the result with its scale, the number of answers. One row for each question, or for each workshop when there are several | The results |
| 5 | What participants said | Two or three quotes, with no name | The written answers, as written |
| 6 | What they will do next | Two or three points with a count: what people will try, what changed, what they ask for | The answers to the questions about what they will do, and before and after scores |
| 7 | Recommendation | One recommendation for the client, and the result it rests on. When no result in the report can carry a recommendation, there is none: delete the box | These results; [next-programme.md](../../warm-outreach/references/next-programme.md) for a later programme |
| 8 | About these results | Which survey, when it ran, how many responses, how averages were made, a plain line when the group is small, and whether quotes were translated | The results and the trainer |
| 9 | Footer | The trainer's name, role and contact, and the client and the workshop | The trainer's details |

- Parts 2 to 4 always carry the number of answers. Beside a score it is the answers to
  that question, not the responses to the survey, and it is a count the results
  themselves show for that question: a question being "required" does not give one. A
  box or a row without one is deleted.
- Part 6 is left out when the survey asked nothing about it. Part 5 is left out with no
  usable comment. It holds a quote only from a workshop in which at least five distinct
  respondents answered (and only from a question at least five of them answered), shown by an identifier in the results that stays the same each time one person answers (a participant ID, an email address or a login; never a response ID, a row number or a timestamp) or confirmed by the trainer as one answer per person, unless
  the trainer says those participants agreed to be quoted. A comment whose own words
  would let the client work out who wrote it is left out and its theme summarised, a theme
  only from a workshop with at least five different people and a question at least five of them answered. A theme that still points to who wrote it (the same incident, role, place or project) is left out too.
- The page says nothing about a price, a fee or a contract.

## How much fits on the page

| Part | Limit |
|---|---|
| Title | About eight words, on two lines at most |
| Opening sentence | Two lines |
| Score table | Six rows at most; a question on one line where it can be shortened without changing it |
| Quotes | Three at most, each one or two sentences |
| What they will do next | Three points, two lines each |
| Recommendation | Two or three lines |
| About these results | Three lines |

A page that holds more than this runs onto a second page and the publisher refuses it.
Cut rows, quotes or words. Give what was cut in the chat.

Fill the slots and do not restyle: the report keeps the template's style block and its
links unchanged, with no style, style sheet or `style` attribute of its own, and every
element closed. The publisher compares the file with the shipped template and refuses
any difference.

## Several workshops of one client

- The score table gets a row for each workshop: the workshop and its date in the first
  column, then its result and its number of answers. With two questions that matter,
  use two short tables or put the second question in "What they will do next".
- The figure at the top is the total, labelled "responses": the same person may have
  answered after each workshop, so the total is not a number of people. The line under
  it gives the number for each workshop, with each workshop's own response rate when
  its participants are known and the trainer confirmed one answer per person, and no
  rate for all of them together.
- A total across workshops is its own row, labelled "All workshops", and only for a
  question asked the same way in each. It is made from all the answers together. When
  one workshop's result for a question was left out, for any reason (too few different people, or a result only one person or one role could have given), give no total for that question either,
  since the total and the other rows would give it back.
- The rule of five distinct respondents for quotes is applied to each workshop on its
  own, not to the total. A workshop with under five, or one where the number of
  different people cannot be verified (a response ID, a row number or a timestamp does
  not show it), gives no quote, unless the trainer says its
  participants agreed to be quoted. Taking its label off does not make its quote safe:
  the client may still know who wrote it. When the results do not show which workshop
  a comment came from and one workshop is under five or cannot be verified, leave the
  quotes out or ask.

## Wording for the figures

The figures in this table are invented, to show the wording.

| Write | Not |
|---|---|
| "4.4 of 5, 14 answers" | "4.4" |
| "12 of 14 said yes" | "Almost everyone said yes" |
| "14 responses" | "14 people answered", when nobody has confirmed that each person answered once |
| "14 of 16 participants answered (88%)", once the trainer confirmed one answer per person | "88% response rate" |
| "18 responses" with no rate, and a question to the trainer, when 16 took part | "113% response rate" |
| "20 responses across two workshops" | "20 people answered", when the same ten may have answered twice |
| "7 of 9 chose 4 or 5. This is a small group, so one answer moves the result a lot." | "78% were satisfied" |
| "Confidence: 2.6 of 5 before (14 answers), 3.9 of 5 after (13 answers)" | "Confidence rose by 50%" |
| "A participant" | A name, initials or a job title only one person has |
| "Several people asked for more time to practise" (the theme, in your words) | "I was the only one on the night shift", a quote that shows who wrote it |

## The private note

For the trainer, in the chat only. Never in the report or in any file.

1. What the results point to: Shift, Shape, both, more Spark workshops or only the
   30-day check-in, with the answers it rests on.
2. How to hand the report over: a short call to go through the results with the person
   who hired the trainer.
3. What to be ready for: the lowest score and the critical comments.
4. The next action: the follow-up message, and the price and proposal steps when the
   client wants an offer. No price in the note.

## The slots in `report.html`

| Part | Slots |
|---|---|
| The file | `{{LANG}}`, `{{TITLE}}` (the file's title) |
| Heading | `{{DOC_KIND}}` ("Workshop results"), `{{CLIENT}}`, `{{DATE_LONG}}`, `{{EYEBROW}}` (the programme and the date of the workshop), `{{HEADLINE}}`, `{{HEADLINE_ACCENT}}` (the last words of the title, in orange), `{{STANDFIRST}}` |
| Responses | `{{RESPONSES}}` (the number), `{{RESPONSES_LABEL}}` ("responses"; "people answered" only when the trainer confirms one answer per person, and for several workshops also that nobody is counted twice), `{{RESPONSE_RATE}}` ("14 of 16 participants (88%)" for one workshop, only when the trainer gave the participants and confirmed one answer per person, and never over 100%; for several, the number for each workshop and each one's own rate; delete the line when there is nothing to say) |
| Two scores at the top | `{{SCORE_1}}`, `{{SCORE_1_LABEL}}` (the question), `{{SCORE_1_N}}` (the number of answers), and the same for `SCORE_2` |
| Scores | `{{SCORES_TITLE}}`, `{{COL_1}}` to `{{COL_3}}` ("Question", "Result", "Answers"), `{{SCORE_ROWS}}` (one `<tr>` for each row: the question, `<td class="result">` with the result, `<td class="answers">` with the number of answers) |
| What participants said | `{{QUOTES_TITLE}}`, `{{QUOTE_1}}` to `{{QUOTE_3}}` (keep the `data-quote` mark on each `<blockquote>`; on any other element the mark is refused) |
| What they will do next | `{{NEXT_TITLE}}`, `{{NEXT_1}}` to `{{NEXT_3}}` |
| Recommendation | `{{RECOMMENDATION_TITLE}}`, `{{RECOMMENDATION}}` |
| About these results | `{{ABOUT_RESULTS}}` |
| Footer | `{{FOOTER_LEFT}}` (the trainer), `{{FOOTER_RIGHT}}` (the client and the workshop) |

Delete a score box, a table row, a quote or a point that has nothing to hold. Never
leave a slot in the file.
