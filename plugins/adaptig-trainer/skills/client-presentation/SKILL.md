---
name: "client-presentation"
description: "Make a short client deck or pitch deck in Adaptig's brand, tailored to one client: about six slides built from the discovery-call notes and the proposal, or from the prospect brief before a first meeting, given as slide text in the chat and as a checked PDF with one page for each slide. Use when: client deck, pitch deck, make the client deck, slides for the client meeting, presentation for the client, present my proposal, tailor the pitch to this client, branded slides, PowerPoint for the client. Uses the bundled fonts, colours, logo and shapes. No Adaptig fee ever goes on a slide. Drafts and files only; nothing is sent."
license: "MIT"
metadata:
  department: "marketing"
  author: "Adaptig"
  version: "0.1.0"
  related: "workshop-proposal, warm-outreach, branding-guidelines, brand-voice, explainer-one-pager"
---

# Client presentation

Turn what the trainer already has for one client into a short deck to show in a meeting
or send afterwards: the notes card of the discovery call and the proposal, in Adaptig's
brand. Three to eight slides, usually six. It is this client's situation and this
trainer's offer, not a company presentation with a client's name pasted in.

This skill makes decks only. A flyer, a handout or a one-page summary is the
`explainer-one-pager` skill; say so and use that. The proposal document is
`workshop-proposal`. The slides a trainer teaches from are `training-materials`.

## Slide text first

Give the deck in the chat first, slide by slide: the title, the lines on the slide, and
one line to say aloud. The trainer can read it at once, correct it, and paste it into
their own slides. Then make the file. A trainer in a chat app must never wait on a
renderer to see their own deck.

## What it is built from

Use what is already in the conversation. In this order:

1. **The notes card** of the discovery call (step 2), or the notes or transcript: the
   client's own words for the problem, who takes part, the tools they use, who decides,
   and the next step with its date.
2. **The proposal** (step 4): the outcomes, the programme, what the client provides and
   the next step. The deck says nothing the proposal does not say.
3. **The prospect brief** of step 2, before the first meeting, when there are no call
   notes and no proposal yet: what the company does, its size and sector, the tools it
   uses and its news, each with its source and date.

The trainer's details, the name, role and contact to show, come from
[trainer-details.md](../brand-voice/references/trainer-details.md). Ask once, at the
end, when they are not saved.

The deck needs the notes card, the proposal or the prospect brief. With none of the
three, ask for one of them once. Do not write a deck about a client from the client's
name alone.

A deck for a first meeting is built from the prospect brief alone, or from the notes when
the call has happened and there is no proposal yet. It shows only facts that have a
source, and nothing the brief marked "not found". What the trainer does not know yet,
such as the problem, who takes part and who decides, is written on the slide as a
question for the client to answer in the meeting, never as a fact about the client. It
describes the workshop in the format, length and group size the notes or the transcript
record as agreed with the client; only where they record none, the standard format from
[programme-formats.md](../brand-voice/references/programme-formats.md), said in one line
as that page asks. Say in the chat that it holds no proposal yet.

Read [deck-spine.md](references/deck-spine.md) for the slides, what goes on each and
where it comes from.

## What goes on a slide, and what never does

- **Tailored to this client.** Every slide carries something this client said or agreed,
  or, before a first meeting, a sourced fact about them or a question for them. A slide
  that could be shown to any client unchanged is rewritten or cut.
- **Never invent** a fact, a number, a quote, a result, a client name or a logo. A quote
  is the client's own words from the notes or the transcript, shown with the speaker's
  role, in this client's own deck only. With no usable quote, leave the quote box out.
- **No Adaptig fee.** A seat fee or a session fee the trainer pays Adaptig never goes on
  a slide, in the notes for a slide or in anything else the client can open.
- **The price stays in the proposal.** By default the deck has no price slide. When the
  trainer asks for one, show only the price in the proposal, exactly as it is written
  there: no new figure, no converted currency, no total the proposal does not have.
  With no price set yet, there is no price slide.
- **Plain words for the names.** The first time "Adaptig", "Spark", "Shift" or "Shape"
  is on a slide, give it its plain clause, as `workshop-proposal` does: Adaptig is an
  AI-adoption training company whose approved workshops independent trainers deliver;
  Spark is hands-on workshops that give all staff practical AI skills; Shift is a small
  group of champions from the client's own team who build real use cases and spread
  them; Shape is the leadership team setting direction, priorities and the rules for AI.
- **Lengths and group sizes** come from the proposal, or before there is one, from what the call notes or the transcript record as agreed;
  only the ones they do not give come from `programme-formats.md`, and tell the trainer that you did.
- **Later stages only on their own slide.** "Where this leads" shows this offer first,
  then only the programmes that are not in this proposal, not already bought and not
  declined, each marked as not part of this offer and priced separately, following
  [next-programme.md](../warm-outreach/references/next-programme.md). A programme the
  proposal offers is this offer, never a next step: a proposal for Shift does not list
  Shift, and a proposal for Shape does not list Shape. When nothing is left, or the
  trainer asks, drop the slide.
- **No claims about other organisations**, no other client's name or logo, and no
  statistic unless it comes from this client's own material or from current approved
  Adaptig material.
- **Nothing for the trainer on a slide.** No "draft", no gap marker, no review note and
  no question that is for the trainer ("check the date with them", "which programme?").
  Those go in the chat reply. The publisher refuses a slide that still carries a
  `{{SLOT}}` or review wording.
- **"TBD", "TODO" and "lorem ipsum" are refused wherever they stand** in the deck's own
  text: a title, a byline, a schedule cell, a footer. When a line of your own needs
  such a word, reword it ("task list", "not set yet"). Two things are read differently,
  and only because they are marked. The client's own words in the quote box keep the
  template's `data-quote` mark: a word such as "TODO" or "[TODO]" inside their sentence
  stays, and the quote is refused only when the whole quote is a placeholder ("TBD",
  "[TODO]", "TODO: add a quote", filler text). A `{{SLOT}}` is different: it is
  refused everywhere, inside a quote too. Never change the client's own words in
  the quote to get the file through. The mark is read only on the template's quote
  element, the `<p data-quote>` inside `<div class="quote">`, for that one quote of one
  or two sentences. On any other element the mark is refused: a heading, a list, a
  cell, a slide. The client's name, when the name itself holds such a word (a company
  called "TBD Logistics"), is written as `<span data-confirmed-name>TBD Logistics</span>`,
  on a `<span>` and nothing else, only
  where the name stands in the text of a slide, and only when the trainer has confirmed
  that this is the name: ask first. A marked name that is empty, or nothing but such a
  word ("TBD"), is refused: that is a name nobody filled in. Never set that mark to get
  a file through, and never on anything but the client's name. The title of the file and the topic you give
  the publisher take the plain name, "TBD Logistics", with no tag: a tag there is shown
  to the client letter for letter, so the publisher refuses it. The plain name passes
  there only because a slide marks that same name. So does the text of an attribute
  such as `alt`.
- **A question for the client is different.** In a deck for a first meeting, what the
  trainer does not know yet goes on the slide as a discovery question the client reads
  and answers in the meeting ("Who would take part?"), as
  [deck-spine.md](references/deck-spine.md) describes. Write it to the client, in plain
  words, with no label such as "unknown", "not found" or "to be confirmed". Once the
  call has happened and there is a proposal, the slides hold answers, not questions.
- **One idea a slide, few words.** Use `brand-voice` for the wording. Too much on a
  slide: cut words or split the slide. Never shrink the type, and never hold text on
  one line with a style of your own: everything wraps inside its slide.

## Build the file

The deck uses the brand kit this plugin already ships, in the sibling
`explainer-one-pager` skill: the fonts, colours, logo and shapes in
`../explainer-one-pager/adaptig-brand/`, and its publisher. Read that folder's
`RULES.md`, and use `branding-guidelines` for the logo and colour rules. This skill adds
only the slide layout, [assets/deck.html](assets/deck.html). It holds no fonts, logos or
shapes of its own.

1. **Copy** `assets/deck.html` into a scratch folder outside the plugin.
2. **Fill it.** Keep the slides this deck needs, fill every slot and delete what is left
   over, unused list rows included. Delete a slide the deck does not need; never hide it.
   A hidden slide is refused, and so is one that a style hides, fades, empties or moves
   off its page in print only: the publisher checks the deck as it is printed, and
   nothing on a slide may be hidden either. No script and no
   `on…` attribute in the file: a deck is plain HTML and CSS. Keep the `<title>`: it
   becomes the title of the PDF.

   **Fill the content; do not restyle.** The look is the template's. Leave the style
   block and the links to the brand kit exactly as they are, and add nothing else that
   styles: no second `<style>`, no other style sheet, no `style` attribute of your own
   (the template's few stay where they are, unchanged), no `hidden`, `width` or
   `height` attribute, and no element beyond the template's own and plain content (a
   paragraph, a list, a table row, bold, a link, a line break). Only a shape goes in
   the `art` box. Close every element you open. The publisher compares the file with
   the shipped template and refuses any difference, naming it. When the trainer wants
   a different look (other colours, sizes or layout), this skill does not make it:
   they use their own file, or `explainer-one-pager` for a one-page handout. Put the client document's language tag in `{{LANG}}`
   (`en`, `zh-Hant-HK`…). Leave the `../adaptig-brand/...` links as they are: the
   publisher resolves them.
3. **Render it** with the publisher:

   ```bash
   python3 "<this skill's folder>/../explainer-one-pager/tools/publish.py" --deck --topic "<client> deck" --out "<output-folder>" "<deck.html>"
   ```

   Use `py -3` or a verified Python 3.9+ `python` on Windows. In Cowork, pass the
   current task's folder with `--out`. The script uses Python's standard library and a
   browser that is already installed (Chrome, Edge, Brave or Chromium); it installs
   nothing.
4. **Read the result.**

   | Result | Meaning and next action |
   |---|---|
   | `SAVED` | A PDF with exactly one 16:9 page for each slide. Look at every slide before you hand it over. |
   | `REJECTED` | Nothing was delivered. Every slide must be exactly one page, and each slide is checked on its own, as it is printed: a slide was hidden or pushed off its page (on screen or only in print), had something hidden on it, held too much and was taller than one page, or had something wider than the slide or a footer that was too long. The line names each slide. Or a slot or review wording was left in, the deck is not three to eight slides, or it carries a script or has no title. Or the file differs from the shipped template: the line names each difference; copy the template again, fill only its content, and do not restyle. Delete a hidden slide, cut words or slides, never the type, and render again. When the line names "TBD", "TODO" or "lorem ipsum" in your own text, fill it in or reword it. When it names markup in the title or `--topic`, write the plain name there. When it says the slide check did not run, the browser on this machine cannot check a deck: say so, and hand over the slide text. |
   | `FALLBACK` + `MESSAGE` | No browser worked. The HTML, with the brand inside it, is in the folder; it is not a checked PDF. Pass the `MESSAGE` line to the trainer as written. |

5. **Look at it.** Where the app can show the file, check every slide: no clipped or
   overlapping text, the logo and shape in place, the footer the same on each slide, no
   placeholder. Without a preview, say that the layout has not been looked at.

## If the trainer needs PowerPoint

The checked file is a PDF. It opens on any computer, presents full screen and looks the
same everywhere. For a deck the trainer can edit:

- **Paste the slide text.** The slide text in the chat is one block for each slide. It
  pastes into the trainer's own PowerPoint, Google Slides or Keynote file.
- **Let the app make it, where it can.** In an app that can create a PowerPoint or a
  Google Slides file itself, make one from the same slide text when the trainer asks.
  Use the palette, the logo files and the shape files from `branding-guidelines`, and
  name Bricolage Grotesque and Figtree as the fonts: both are free to install, and a
  computer without them shows its own font. Say plainly that this file was not checked
  by the publisher, and look at every slide.
- **Change the source.** The filled `deck.html` is the source of the PDF. Change the
  words there and render again.

Never rename a PDF or an HTML file to `.pptx`, and never call the PDF a PowerPoint.

## Deliver

Give the slide text first. Then the file, with where it is saved, its real format and
whether you looked at it. Under that, in the chat only: what was left out and why, what
the trainer should check, and any detail still missing.

Drafts and files only. Never send, share, upload or post the deck. The trainer presents
it and sends it.

## Failure and fallback

No notes, no proposal and no prospect brief: ask for one of them. No browser: hand over the publisher's HTML
and its message. No Python, but the app can write files: the publisher cannot run, so
there is no `FALLBACK` file and no `MESSAGE`. Write the deck as self-contained HTML
with the tools the app has, with the styles inside the file and the colours and fonts
that `branding-guidelines` names, and say what it is: HTML that the publisher did not
check, with the logo and shapes only if the app could put the real files inside it.
Never hand over the scratch copy of the template: its links to the brand pack lead
nowhere outside the plugin. When that cannot be done either, give the slide text and
state that no branded file could be made in this app. No file tools at all: the slide
text in the chat is the deliverable; say that no file could be made in this app. A Chinese deck on Linux
needs the font check in [languages.md](../brand-voice/references/languages.md). A
request for a flyer or a handout: `explainer-one-pager`. A request to send the deck to
the client: decline that part and hand over the file.

## Language

Answer the trainer in the language they write to you in. Choose the client document’s language in this order: the trainer’s choice for this document, their saved client language, then the brief or notes. [languages.md](../brand-voice/references/languages.md) says how to choose it, how to write Traditional Chinese (Hong Kong), and how to set the language of a file.


## Self-Improvement Loop

Suggest one change only when a real run shows a repeatable gap that would change a future run: a slide trainers keep asking for, or a layout that keeps overflowing. Describe it with an invented client; never put a real client's name, words or price into a suggestion. Do not silently alter an installed skill.
