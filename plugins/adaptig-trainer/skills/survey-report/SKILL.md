---
name: "survey-report"
description: "Turn the survey results of a workshop into a short client report in Adaptig's brand: how many responses there were, the scores with the number of answers beside each, what participants said with no names, what they will do next and one recommendation, given as text in the chat and as a checked one-page PDF. Also gives the trainer a private note on the next step with this client. Use when: client report, write the client report, survey results, feedback results, evaluation results, post-workshop report, results for the client, turn the survey into a report, what did participants say. Works only from results the trainer supplies. Never invents a number and never names a participant. Drafts and files only; nothing is sent."
license: "MIT"
metadata:
  department: "content"
  author: "Adaptig"
  version: "0.1.0"
  related: "explainer-one-pager, warm-outreach, brand-voice, branding-guidelines, linkedin-workshop-post"
---

# Survey report

Turn the survey results a trainer has after a workshop into two things:

1. **A client report.** One page in Adaptig's brand for the person who hired the trainer:
   how many responses there were, the scores, what participants said, what they will do
   next and one recommendation.
2. **A private note for the trainer.** The natural next step with this client. It is
   given in the chat only.

It covers one or several workshops of the same client. A flyer, a handout or an agenda is
the `explainer-one-pager` skill. A public post about the workshop is
`linkedin-workshop-post`.

## Report text first

Give the whole report in the chat first, part by part, with the working for every
figure. The trainer can read it at once, check it against the results and correct it.
Then make the file. A trainer in a chat app must never wait on a renderer to see their
own report.

## What it is built from

Only what the trainer gives you in this conversation:

1. **The results**: the export from the survey tool, a spreadsheet, a PDF of results, or
   pasted answers. For several workshops, one set for each. If the export shows only
   some of the comments, ask for all of them.
2. **The number of participants** in each workshop, and whether each person could answer
   only once, for the response rate. Ask once for what is missing.
3. **The workshop**: the client, the programme, the date and who it was for, from the
   conversation, the proposal or the agenda.
4. **The trainer's details** for the footer, from
   [trainer-details.md](../brand-voice/references/trainer-details.md).

With no results, ask for them once. Do not write a report from the trainer's impression
of the day, and never fetch results from a survey tool yourself.

Use the results for this report only. Do not save participants' answers in the trainer's
profile or in any other file.

## Count before you write

1. **Take out the columns that identify a person**: names, email addresses, phone
   numbers, staff numbers. They are not needed for a report. Before you take them out,
   look for an identifier that stays the same each time one person answers (a
   participant ID, an email address, a login) and note, for each workshop, how many
   different people it shows. That is the number of distinct respondents, and the quote
   rule needs it. A response ID, a row number or a timestamp is not a person: a survey
   tool gives a new one to every submission, so it shows how many forms came in and
   nothing about who sent them.
2. **Count the responses.** One row or one form is one response, not one person: a
   survey that can be answered twice gives two rows for one person. Count them yourself
   and compare with the total the export gives. When the two differ, say so and ask.
3. **Count the answers to each question.** A blank answer is not a zero. It is left out,
   so a question can have fewer answers than the survey has responses.
4. **Note the scale** of every scored question ("1 to 5", "0 to 10", "yes or no") and
   which end is good. When the results do not show it, ask.
5. **Calculate with a tool when the app has one**, such as a code or spreadsheet tool,
   not by eye. Without one, show the working in the chat so the trainer can check it.

## The numbers

- **Never invent a number.** Every figure in the report is in the results, or is counted
  or calculated from them. A figure you cannot trace is left out. No estimate, no
  "about", no rounding up.
- **The number of answers beside every score.** It is the number of answers to that
  question, not the number of responses to the survey: people skip questions, and a
  survey can show a question to some people only. Write "4.4 of 5, 14 answers", never
  "4.4" alone. The count must be one the results themselves show: a count the export
  gives for that question, or rows in which you can count the answers to it. A question
  marked "required" proves nothing, and neither does the survey's total: never use the
  total as a question's count. With no such count, ask once for the count the survey
  tool shows for that question, or for the rows. A score without one is left out of the
  report. Say in the chat which scores were left out and why.
- **Scores as the results give them.** An average the export already shows is used as it
  is. An average you calculate has one decimal and its scale. Where a count says it
  better, use the count: "12 of 14 said yes".
- **Responses are not people.** One form is one response, and the same person can fill
  in a survey twice. So the word is "responses" everywhere: in the chat, at the top of
  the page and in "About these results" ("14 responses"). Write "people answered" or
  "participants answered" only when the trainer confirms one answer per person. A count
  of forms does not show it. With several workshops for the same group, the same
  person may have answered after each one, so the forms added together are not a number
  of people either: call the total "responses" ("20 responses across two workshops"),
  and write a number of people for all of them only when the trainer confirms that
  nobody is counted twice.
- **A response rate only when** the trainer gave the number of participants and
  confirmed one answer per person: "14 of 16 participants answered (88%)", with both
  numbers. Without both, give the number of responses and no rate.
- **Never a rate over 100%.** More responses than participants means that someone
  answered twice or that a number is wrong. Show no rate, say what you found and ask.
- **A response rate for each workshop.** With several workshops, each one gets its own
  rate, from its own responses and its own participants, under the same two
  conditions. No rate for all the workshops together: adding them up counts the same
  people more than once.
- **No result gives away one person's answer.** Fewer than five different people answered a question: no score and no count on the page for that question, since "0 of 1 found it useful" after a one-to-one session says what that person answered without naming them. Different people are counted as for quotes: five answers are not five people, since one person may answer more than once. It is shown by an identifier that stays the same each time one person answers, noted before the identifying columns are taken out, or by the trainer confirming one answer per person. With neither, ask the trainer once whether each person could answer only once, and until it is known, treat the question as under five. The same goes for a result only one person or one role could have given. Say in the chat what was left out and why. A follow-up, a proposal or a post never uses a result the report left out.
- **A small group is said to be small.** With fewer than ten answers to a question, give counts
  ("7 of 9 chose 4 or 5") in place of percentages and averages, and write on the page
  that this is a small group, so one answer moves the result a lot. Say the same in the
  chat.
- **Several workshops stay apart.** Each workshop has its own row, its own score and its
  own number of answers. A figure for all of them together is given only when the
  question and the scale were the same in each. It is calculated from all the answers
  together, never an average of averages, and it is labelled as the total. When one
  workshop's result for a question was left out, for any reason (too few different people, or a result only one person or one role could have given), give no total for that question either:
  "9 of 10" for one workshop and "9 of 11" for all of them tells the client what the
  other one answered.
- **A change needs two measurements.** "Confidence went from 2.6 to 3.9" needs a before
  and an after answer in the results, to the same question on the same scale, scored the same way (the same lowest and highest answer, and high meaning the same thing). With a different scale or a turned scale, there is no change to claim: give the two scores apart, each with its own scale and its number of answers ("4 of 5 from 12 answers before, 5 of 10 from 10 after"). Give both numbers of answers. One score after the
  day shows no change. A change in people is claimed only from answers that can be matched to the same person before and after
  (an identifier that stays the same, as for quotes), and only when at least five different people can be matched, each with one answer before and one after: a person who answered more than once at either time is not matched. Without that, the people who answered
  may not be the same, so give the two scores as two groups ("2.6 from 12 answers before,
  3.9 from 10 after"), each score only when it passes the five-people rule on its own, and do not say that the participants changed.
- **No comparison with other clients**, no "industry average", no target and no
  benchmark, unless this client's own material gives one. Compare only this client's
  own workshops with each other.
- **A score is not a result for the business.** High satisfaction and attendance do not
  prove a new skill, time saved or money earned. Do not write that they do.

## What participants said

- **Quotes carry no name.** No name, initials, email address or job title that only one
  person has. Write "a participant", or the team when the team is large enough that it
  does not point to one person.
- **Never name a participant** anywhere in the report: not in a quote, not beside a
  score, not in "what they will do next", not in the file name. This holds when the
  results carry names and when the trainer knows who wrote what.
- **Take a name inside a quote out.** When a participant names a colleague, a manager or
  a customer, replace the name with "[a colleague]" or "[a customer]". Do this only when
  what is left identifies neither the writer nor the person named. Otherwise leave the
  quote out.
- **Screen the words themselves.** Taking the name off a quote is not enough. Before a
  quote goes in, read it for anything that would let the client work out who wrote it:
  a role, a shift, a team of one, a location, a project, an event, or any other detail
  that only one or a few people share ("I was the only one on the night shift"). Leave
  that quote out and summarise its theme in your own words, a theme too only from a workshop with at least five different people and a question at least five of them answered. A theme that still points to who wrote it (the same incident, role, place or project) is left out too. Do not cut the detail out to
  save the quote.
- **Their own words.** A quote is written as the participant wrote it. Shorten it only
  with "…". Correct nothing but an obvious typing error. A translated quote is marked as
  translated in "About these results".
- **A fair choice.** Two or three quotes that show what most people said, and the
  critical one when there is one. A report with only praise is not believed. A comment
  often tells the client more than an average does, so choose with care.
- **Five distinct respondents, or no quotes.** A quote is used only from a workshop
  with at least five distinct respondents: five different people who answered. Five
  responses are not enough: three people who each answer twice give six. The number
  of different people is known in two ways only: when the results carry an identifier
  that stays the same each time one person answers (a participant ID, an email address
  or a login; never a response ID, a row number or a timestamp) and it shows five or
  more different people, noted before the identifying columns were taken out; or when
  the trainer confirms one answer per person. An anonymous export gives every
  submission its own response ID, so six submissions from three people look like six
  respondents. With neither, use no quote from that workshop. Ask the trainer once whether each person could answer only once.
  When it cannot be verified, or it is under five, there is no quote and no theme from that workshop either, and
  none from a question that fewer than five different people answered:
  a theme in your own words still tells the client what the one or two people there wrote.
  Say in the chat that its comments were left out and why.
  The one exception: the trainer says
  those participants agreed to be quoted. Count each workshop on its own, never the
  report's total: in a report on one workshop with three people and one with twelve,
  quote only from the twelve. When the results do not show which workshop a comment
  came from and one of the workshops is under five or cannot be verified, leave the
  quotes out, or ask which workshop each comment came from.
- **Never write a quote yourself,** join two answers into one or improve what someone
  wrote. With no usable comment, leave the quotes out.

## What changed, and what they will do next

Use only what the answers say: a before and an after score for the same question, and the
answers to questions such as "What will you do differently?" or "What will you try this
week?". Group them into two or three plain points with a count: "Eleven of 14 answers
named a task they will try this week, most often reports." Requests and worries count
too: more practice time, unclear rules, a tool they cannot use. With no such question in
the survey, leave this part out and say so in the chat. The same rule as for scores holds
here: a question that fewer than five different people answered, counted the same way, gets
no count, no summary and no recommendation built on it, since "1 of 1 said they will try
reports" says what that person answered. Say in the chat what was left out.

## The recommendation

One recommendation, for the client, that follows from these results: what to do in the
next weeks so that people keep using what they learned. Name the result it rests on,
never on a result the report left out. Do not promise an outcome. Give no price.
When no result in the report can carry a recommendation, there is none: delete the
recommendation box, and say in the chat that the results were too few to rest one on.

A later programme may be named in one plain sentence when the results point to it, as
[next-programme.md](../warm-outreach/references/next-programme.md) says: Shift is a
small group of champions from the client's own team who build real use cases and spread
them; Shape is the leadership team setting direction, priorities and the rules for AI.
Never offer again what the same team just had or already has, nor what the client
declined; more Spark for other teams that asked is fine. The offer itself, with
its own message, is the follow-up in the share step.

## What the client reads

The report is for the client. The first time "Adaptig" or "Spark", "Shift" or "Shape" is
in the text, give it one plain clause, as `explainer-one-pager` does. Use `brand-voice`
for the wording: plain, specific, no praise for the trainer. Open questions, doubts
about the data and anything else for the trainer go in the chat, never on the page: no
"draft", no gap marker, no `{{SLOT}}`. The publisher refuses a page that still carries
one. It also refuses "TBD", "TODO" and "lorem ipsum" wherever they stand in your own
text: a title, a table cell, a footer. When a line of your own needs such a word,
reword it ("task list", "not set yet").

Two things on the page are read differently, and only because they are marked:

- **A quote.** Each quote in the template carries the mark `data-quote`. Keep it. The
  publisher reads what is inside as the participant's own words: a quote that holds
  "TODO", "[TODO]", "lorem ipsum" or "draft" in a sentence is published as it was
  written. A quote is refused only when the whole quote is a placeholder: "TBD",
  "[TODO]", filler text, or a label such as "TODO: add a quote". A `{{SLOT}}` is
  different: it is refused everywhere, inside a quote too. Never change a
  participant's words to get the page past the check. The mark is read only on the
  template's quote element, `<blockquote data-quote>`, for one quote of one
  or two sentences. On any other element the mark is refused: a heading, a list, a
  cell, a whole section.
- **The client's name.** Only when the name itself holds such a word (a company called
  "TBD Logistics"), and only when the trainer has confirmed that this is the name:
  write it as `<span data-confirmed-name>TBD Logistics</span>`, on a `<span>` and
  nothing else, and only where the name
  stands in the text of the page. Ask the trainer first. Never set that mark to get a
  page through, and never on anything but the client's name: on more than one short
  name it is refused. So is a marked name that is empty or nothing but such a word
  ("TBD"): that is a name nobody filled in. The title of the file and the topic you give the publisher take
  the plain name, "TBD Logistics", with no tag: a tag there is shown to the client
  letter for letter, so the publisher refuses it. The plain name passes there only
  because the page marks that same name. So does the text of an attribute such as
  `alt`.

Read [report-spine.md](references/report-spine.md) for the parts of the page, how much
fits and the slots.

## Build the file

The report uses the page layout, fonts, colours, logo and shapes this plugin already
ships in the sibling `explainer-one-pager` skill, and its publisher. Read that folder's
`adaptig-brand/RULES.md`, and use `branding-guidelines` for the logo and colour rules.
This skill adds only the report page, [assets/report.html](assets/report.html).

1. **Copy** `assets/report.html` into a scratch folder outside the plugin.
2. **Fill it.** Fill every slot and delete what has nothing to hold: a score box, a
   table row, a quote, a point. Put the report's language tag in `{{LANG}}` (`en`,
   `zh-Hant-HK`…). Leave the `../adaptig-brand/...` links as they are: the publisher
   resolves them.

   **Fill the content; do not restyle.** The look is the template's. Leave the style
   block and the links exactly as they are, and add nothing else that styles: no
   second `<style>`, no other style sheet, no `style` attribute of your own (the
   template's few stay where they are, unchanged), no `hidden`, `width` or `height`
   attribute, and no element beyond the template's own and plain content (a paragraph,
   a list, a table row, bold, a link, a line break). Close every element you open. The
   publisher compares the file with the shipped template and refuses any difference,
   naming it. When the trainer wants a different look (other colours, sizes or
   layout), this skill does not make it: they use their own file, or
   `explainer-one-pager` for a page of another kind.
3. **Render it** with the publisher:

   ```bash
   python3 "<this skill's folder>/../explainer-one-pager/tools/publish.py" --report --topic "<client> workshop results" --out "<output-folder>" "<report.html>"
   ```

   Use `py -3` or a verified Python 3.9+ `python` on Windows. In Cowork, pass the
   current task's folder with `--out`. The script uses Python's standard library and a
   browser that is already installed (Chrome, Edge, Brave or Chromium); it installs
   nothing.
4. **Read the result.**

   | Result | Meaning and next action |
   |---|---|
   | `SAVED` | A PDF of exactly one A4 page. Look at it before you hand it over. |
   | `REJECTED` | Nothing was delivered. The page ran onto a second page, or a slot or review wording was left in. Cut rows, quotes or words, never the type, and render again. Or the file differs from the shipped template: the line names each difference; copy the template again, fill only its content, and do not restyle. When the line names "TBD", "TODO" or "lorem ipsum" in your own text, fill it in or reword it. When it names markup in the title or `--topic`, write the plain name there. |
   | `FALLBACK` + `MESSAGE` | No browser worked. The HTML, with the brand inside it, is in the folder; it is not a checked PDF. Pass the `MESSAGE` line to the trainer as written. |

5. **Look at it.** Where the app can show the file, check the page: every score has its
   number of answers, no clipped or overlapping text, no name, no placeholder. Without
   a preview, say that the layout has not been looked at.

More than fits on one page, for example four workshops with six questions each: put the
two or three questions that matter most on the page and give the full table in the
chat for the trainer to send with it, holding only what passed the same rules as the page: a
result the report left out stays out of the table, and so does a total that would give it back.

## The private note

After the report, give the trainer a private note in the chat only. It never goes in the
report or in any file the client can open. Four short parts:

1. **What the results point to.** Follow the table "What you saw decides what you
   offer" in `next-programme.md`: answers asking how to go further point to Shift;
   questions from leaders about rules, risk, tools or direction point to Shape, and the same questions from staff are not a reason to offer Shape (in an all-staff workshop, "which AI tool are we allowed to use?" asks for a rule the leaders have not set yet: say so to the trainer, and offer Shape only when a leader asks or the trainer says the leaders want it); both point to both;
   high scores and other teams asking point to more Spark workshops; none of these points
   to the 30-day check-in only. Name the answers it rests on, never a person: candidates
   for Shift come only from what the trainer saw in the room (the people clearly ahead),
   never from who wrote an answer, a named survey export included. Never offer again what the same team just had or
   already has, nor what the client declined or what is in a proposal they already have;
   more Spark for other teams that asked is fine.
2. **How to hand the report over.** Suggest a short call with the person who hired the
   trainer to walk them through the results, in place of only sending the file. That
   conversation is the natural opening for the next step.
3. **What to be ready for.** The lowest score and the critical comments, in one line
   each, so the trainer is not surprised by a question.
4. **The next action.** The follow-up message is the share step
   (`/adaptig-trainer:share-workshop`, or “Share the workshop”), and a price for Shift or Shape is the price step
   and the proposal step. No price in the note.

Refer to people in the note as the results do. A name stays in the chat.

## Deliver

Give the report text first, with the working. Then the file, with where it is saved, its
real format and whether you looked at it. Then the private note, clearly marked as for
the trainer only. Under that: what was left out and why, and what the trainer should
check.

Say this once, before the trainer sends anything: "Read every response yourself before
you share this. I can misread an export."

Drafts and files only. Never send, share, upload or post the report or the results. The
trainer checks it and sends it.

## Failure and fallback

No results: ask for them. Results as a picture or a scan you cannot read with certainty:
say which figures you could not read and ask for the export or the numbers; never guess a
digit. No number of participants, or no word on whether each person answered once: give
the number of responses and no rate. No browser: hand over the publisher's HTML and its
message. No Python, but the app can write files: the publisher cannot run, so there is no
`FALLBACK` file and no `MESSAGE`. Write the report as self-contained HTML with the tools
the app has, with the styles inside the file and the colours and fonts that
`branding-guidelines` names, and say what it is: HTML that the publisher did not check,
with the logo only if the app could put the real file inside it. Never hand over the
scratch copy of the template: its links to the brand pack lead nowhere outside the
plugin. When that cannot be done either, give the report text and state that no branded
file could be made in this app. No file tools at all: the report text in the chat is the
deliverable; say that no file could be made in this app. A Chinese report on Linux needs
the font check in [languages.md](../brand-voice/references/languages.md). A request to
send the report to the client: decline that part and hand over the file. A request to
name who gave a low score: decline; the report and the note do not single out a
participant for the client.

## Language

Answer the trainer in the language they write to you in. Choose the client document’s language in this order: the trainer’s choice for this document, their saved client language, then the brief or notes. [languages.md](../brand-voice/references/languages.md) says how to choose it, how to write Traditional Chinese (Hong Kong), and how to set the language of a file.


## Self-Improvement Loop

Suggest one change only when a real run shows a repeatable gap that would change a future run: a survey export this skill keeps misreading, or a part of the report clients keep asking for. Describe it with invented results; never put a real client's name, a participant's words or a real score into a suggestion. Do not silently alter an installed skill.
