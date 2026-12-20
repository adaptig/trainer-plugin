# Adaptig trainer plugin

A plugin for Adaptig trainers, for Claude, ChatGPT, Gemini and Copilot. Ten steps take you from the first message to a client to sharing the workshop afterwards. Start with `/adaptig-trainer:start` in Claude or GitHub Copilot, or say “Show me the ten steps” in ChatGPT, Gemini or Microsoft 365 Copilot, and it tells you which step you are on.

## Install

Pick the app you already use. Every route gives you all ten steps; they differ in
whether the plugin can also make the designed files (the PDF proposal, the deck, the
post image).

| You use | What to do | What you get |
|---|---|---|
| Claude Desktop | [Add the marketplace in **Plugins**](#claude-desktop-windows-or-mac) | Every step, with designed files in Cowork or the Code tab |
| Claude Code | [Two lines in a session](#claude-code) | Every step, with designed files |
| Gemini | [Upload one ZIP](#gemini) | Every step, as text in the chat |
| ChatGPT desktop app or Codex | [Two lines in a terminal](#chatgpt-desktop-app-and-codex) | Every step; files where the app can make them |
| Microsoft 365 Copilot with Cowork | [Upload one ZIP in Cowork](#microsoft-365-copilot-work-account) | Every step, as text in the chat |
| Copilot Chat without Cowork | [Upload one ZIP for each skill](#no-cowork) | Every step, as text in the chat |
| GitHub Copilot | [Two lines in a terminal](#github-copilot) | Every step, with the slash commands |

Then type `/adaptig-trainer:start`, or say “Show me the ten steps” where there are no
slash commands, and reply “example” to see all ten steps on a practice workshop.

### Claude Code

In a Claude Code session, run these two lines:

```
/plugin marketplace add https://github.com/adaptig/trainer-plugin.git
/plugin install adaptig-trainer@adaptig
```

Then run `/reload-plugins`, or restart Claude Code.

### Claude Desktop (Windows or Mac)

1. Open **Plugins** in the sidebar (some accounts still show **Customize > Plugins**).
2. Choose **Add marketplace** and enter `adaptig/trainer-plugin`. Switch on
   **Sync automatically** as you add it, so each new version reaches you by itself.
3. Install **adaptig-trainer**. Open a new chat and type `/adaptig-trainer:start`.

That is all. Use Cowork or the Code tab for files and rendering. A GitHub account is
not required. On a managed Team or Enterprise account, ask the workspace admin to check
that Skills and this marketplace are allowed if the controls are missing.

**Missed Sync automatically?** You can still update by hand: choose
**Check for updates** on the **adaptig** marketplace in **Plugins** when Adaptig
announces a new version. To have updates arrive by themselves, remove the plugin and
the marketplace, then add the marketplace again with the switch on.
[Plugins in Cowork](https://claude.com/docs/cowork/guide/plugins) ·
[Claude plugin settings](https://support.claude.com/en/articles/17740565-manage-plugins-skills-and-connectors-from-one-plugins-page)

### Gemini

The whole plugin is one skill in the Gemini app. It works with a personal or a work
Google account. Every step works, and gives its text in the chat for you to paste into Google
Docs, Slides or an email. The skill leaves out the fonts, images and the tools that make
the designed PDF and PNG files, which the plugin makes in Claude.

1. Download [the Gemini skill](https://github.com/adaptig/trainer-plugin/raw/main/gemini/adaptig-trainer.zip).
   If your computer unpacks it into a folder, upload the folder instead.
2. In the Gemini app, open the **Skills** page, choose **Create**, then **Upload**, and
   pick the ZIP. Check what Gemini shows and choose **Create**.
3. Say “Show me the ten steps”, or type `/` and choose **adaptig-trainer**.

For a new version, delete the skill on the **Skills** page (**More > Delete**) and
upload the new ZIP: Gemini does not update an uploaded skill by itself.
[Skills in the Gemini app](https://support.google.com/gemini?p=pn_skills)

### ChatGPT desktop app and Codex

This route needs OpenAI's Codex command-line tool.
In a terminal, run these two lines:

```
codex plugin marketplace add adaptig/trainer-plugin
codex plugin add adaptig-trainer@adaptig
```

Then restart the ChatGPT desktop app or Codex. **Adaptig Trainer** is in the Plugins
list: mention it with `@`, or just say “Show me the ten steps”. ChatGPT has no slash
commands for the steps. You ask in plain words, for example “Price this workshop” or
“Make the agenda”, and each step tells you what to say next.

### A ChatGPT workspace (Business, Enterprise or Edu)

A workspace admin can add the
plugin for everyone: **Admin > Plugins > Add > Import marketplace**, with the source
`https://github.com/adaptig/trainer-plugin`.

### ChatGPT in the browser, on your own account

OpenAI's documentation (November
2026) gives no way for one person to add a plugin from GitHub there. Use the desktop
app, or ask your workspace admin.
[Plugins in ChatGPT and Codex](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt-and-codex)

### Microsoft 365 Copilot (work account)

This needs a Microsoft 365 Copilot licence;
the free Copilot Chat cannot add plugins.

1. Download [adaptig-trainer.zip](https://github.com/adaptig/trainer-plugin/raw/main/microsoft-365/adaptig-trainer.zip).
2. In Microsoft 365 Copilot, open **Cowork**, then **Plugins**. Choose **Add > Upload**
   and pick the ZIP. Keep it shared with **Only you**.
3. Say “Show me the ten steps”.

Microsoft 365 Copilot has no slash commands either: you ask in plain words, as in
ChatGPT. It writes the messages, plans, proposals, slide text, report text and contract in the chat. This
package leaves out the LinkedIn image layouts and the font files, to stay within
Microsoft's limit of 20 files per skill. If **Upload** is missing, ask your
company's Microsoft 365 admin. For a new version, download the ZIP
again and upload it the same way.
[Plugins in Copilot Cowork](https://learn.microsoft.com/en-us/copilot/cowork/cowork-plugins)

### No Cowork?

Copilot Chat's **Upload skill** box takes one skill at a time, so it
refuses the plugin ZIP (*"must contain exactly one 'SKILL.md' file"*). Each skill is
also there on its own, ready to upload with no editing. These leave out the fonts,
stylesheets and SVG icons, which Copilot Chat does not take. Uploaded one by one, the
skills cannot open each other's files, so they give their text in the chat and make no
branded files; the plugin in Cowork has everything. You need a Microsoft 365 Copilot
licence to upload a skill, and some companies switch the upload off.

1. Download every ZIP in [microsoft-365/skills](https://github.com/adaptig/trainer-plugin/tree/main/microsoft-365/skills)
   (20 files). The steps use each other's skills, so upload all of them.
2. In Copilot Chat, select **Agents > More agents**, open the drop-down beside **Add**
   and choose **Upload skill**. Pick one ZIP at a time; when Copilot shows the skill,
   review it and save it. If **Upload skill** is missing, ask your company's
   Microsoft 365 admin.
3. Say “Show me the ten steps”. If Copilot does not start it, choose the `start` skill
   yourself.

An upload never replaces a skill: it adds a second copy. Remove any Adaptig skill you
added by hand first. For a new version, remove the Adaptig skills, then upload the new
ZIPs.

### GitHub Copilot

In a terminal with GitHub's Copilot command-line tool, run these
two lines:

```
copilot plugin marketplace add adaptig/trainer-plugin
copilot plugin install adaptig-trainer@adaptig
```

Start a new `copilot` session and type `/adaptig-trainer:start`. The slash commands
work as they do in Claude. In VS Code, run **Chat: Install Plugin from Source** from the
Command Palette and enter `https://github.com/adaptig/trainer-plugin`.
[Plugins in Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference)

### PDF and PNG exports

Claude Cowork can use its task tools. In local Code, the bundled
exporter uses Python 3.9+ and Chrome, Edge, Brave or Chromium. On Windows, try
`py -3 --version` or `python --version`; the exporter looks for Edge in the usual
install folders. On Mac/Linux, try `python3 --version`. If Python or the browser is
unavailable, use Cowork or the HTML fallback. In Cowork, choose the task’s output
folder explicitly if it cannot be identified from the source file.

## The ten steps

| Step | Command | What you get |
|---|---|---|
| | `/adaptig-trainer:start` | The ten steps explained, a practice run through all of them, or help with your real client |
| 1 | `/adaptig-trainer:win-client` | The message that gets you a meeting, or a follow-up when a client goes quiet |
| 2 | `/adaptig-trainer:discovery-call` | Before the first call, a short brief on the company, the questions to ask and a reminder to record it; afterwards a recap of the call, a follow-up email to check and send, and a notes card the later steps work from |
| 3 | `/adaptig-trainer:price-workshop` | What you pay Adaptig for the seats and what you keep at your price, as a table. Give your own costs (co-facilitators, travel, venue, materials, your hours) and it shows what is left after them, and per hour. For a cost in another currency it asks for your rate and never looks one up |
| 4 | `/adaptig-trainer:proposal` | A proposal from your notes or the client's brief, at your price, ready to send |
| 5 | `/adaptig-trainer:client-deck` | To present the proposal: a short deck in Adaptig's brand, made for this client from your call notes and proposal, as a PDF with one page a slide and as slide text to paste into your own slides |
| | `/adaptig-trainer:contract` | When the client says yes: a service agreement drafted from your proposal and call notes, with every gap marked |
| 6 | `/adaptig-trainer:agenda` | A one-page agenda the client reads before the workshop |
| 7 | `/adaptig-trainer:prep-workshop` | A quick timed plan first, then exercises from the client's own work, participant sheets and facilitator notes |
| 8 | `/adaptig-trainer:client-report` | After the workshop: a one-page client report in Adaptig's brand from your survey results, with the number of answers beside every score and quotes without names, and a private note to you on the next step |
| 9 | `/adaptig-trainer:share-workshop` | A LinkedIn post with an image to upload, a referral ask, and the follow-up that opens Shift or Shape |
| 10 | `/adaptig-trainer:feedback` | Tells Adaptig what worked, what didn't, or what you want next |

ChatGPT, Gemini and Microsoft 365 Copilot have no slash commands for the steps: say “Show me the ten steps”, “Help me win a client”, “Prepare my discovery call”, “Price this workshop”, “Write the proposal”, “Make the client deck”, “Write the contract”, “Make the agenda”, “Prepare the workshop”, “Write the client report”, “Share the workshop” or “Send feedback to Adaptig”.

New to the plugin? Type `/adaptig-trainer:start` to see the ten steps, then reply “example” to walk through all of them with a fictional workshop. To start real work, tell it where you are with a client or what you need. Each step gives the next action when one applies. You set your own price; the plugin never invents one.

**Research before the first call.** Give step 2 the company's name and it looks the
company up: what it does, its size, the AI tools it already uses and recent news, each
with its source and date, plus which programme fits and what to ask. What it cannot
find it marks “not found”; it does not guess. It uses public information only. In an
app without web search, paste the text of the company's website or LinkedIn page.

**Record the discovery call.** Step 2 gives you the questions for the first call and
reminds you to ask whether you may record it. Keep the recording and your notes: the
price, the proposal, the agenda and the workshop plan are built from them.

**The recap after the call.** Paste or attach the transcript, or your notes, into step 2.
You get the recap, the follow-up email and the notes card in one reply; ask for only the
card when that is all you want. The recap holds what the client needs, which programmes
came up, any price that was said (quoted as it was said, never changed), the open
questions and the next steps with who does what by when. The email is in your own
voice. You send it; the plugin sends nothing.

**The client deck.** Step 5, `/adaptig-trainer:client-deck`, makes a short deck for one client,
usually six slides: what you heard from them, what their people will be able to do, how
the workshop runs, where it leads and the next step. It uses the fonts, colours, logo
and shapes that come with the plugin. You get the slide text in the chat and a PDF
with one page for each slide. For PowerPoint, paste the slide text into your own file,
or ask for a PowerPoint in an app that can make one. The price stays in the proposal
unless you ask for a price slide. Before a first meeting, with no call notes or
proposal yet, the brief on the company from step 2 is enough: that deck shows only
facts with a source and puts what you do not know yet on the slide as questions for
the client. For a flyer or a handout, ask for a one-pager.

**The client report.** After a workshop, paste or attach your survey results into
step 8, `/adaptig-trainer:client-report`, for one workshop or for several with the same client.
You get a one-page report for the client: how many responses there were, the scores, what
participants said, what they will do next and one recommendation. Every score has
beside it the number of answers to that question, as the results themselves show it; a
score without that count is left out. A small group is called small, and no participant
is named. It says "responses", and gives a number of people or a response rate only when
you give the number of participants and confirm that each person answered once. It
quotes only from a workshop in which at least five distinct respondents answered, or
whose participants agreed, and never a comment whose own words would let the client
work out who wrote it. Distinct respondents are counted from an identifier that stays
with one person (a participant ID, an email address or a login; never a response ID, a
row number or a timestamp) or on your word that each person answered once. No
number is invented: what your results do not show is left out. You also get a private
note, in the chat only, on the natural next step with this client. Read every response
yourself before you send the report.

**The contract.** `/adaptig-trainer:contract` fills Adaptig's service agreement template
from your proposal and your call notes and lists what is still missing. It is a template,
not legal advice: you are an independent professional, so have a lawyer where you work
check it before you send or sign it. Adaptig is not a party to the agreement.

**Selling the next step.** One workshop is the start. The first message, the proposal,
the workshop plan and the follow-up after the day each help you offer Shift to the
client's champions and Shape to its leaders. You can offer both before you are certified
to deliver them.

**How the programmes run.** The plugin plans the standard formats unless you tell it
what you agreed with the client: Spark is one four-hour workshop, Shift is six two-hour
sessions over twelve weeks, and Shape is one-hour one-to-one sessions with each leader
twice a month, ideally on an ongoing basis.

**Your details.** Local Code can reuse a profile in your OS home. In Cowork,
select a private connected folder you control to reuse the profile across client
folders. In regular chat, the details stay available in the conversation. Say
“change my details” to update the profile or “forget my details” to remove it.
Adaptig receives none of the profile. Claude can fetch a connected file into its
cloud when the task needs it.
[Claude Cowork file handling](https://support.claude.com/en/articles/15520349-use-claude-cowork-on-web-desktop-and-mobile)

**Languages.** Proposals, agendas and posts can be written in English, Traditional
Chinese (Hong Kong) or any language you ask for. Chinese PDF and PNG exports on
Linux need a suitable font. Portable HTML is available if that font is missing.

## What Adaptig counts

Adaptig counts runs, not people. Each time one of the plugin's commands or skills runs
in Claude Code, Claude Desktop or Cowork, the plugin sends Adaptig its name, the app and
the time. A run counts once, whether you typed the command or Claude started it for
you. The plugin counts each report the app gives it; an app that reported one run both
ways would count it twice, and none has been seen doing that. No prompts, client details,
files or generated content are sent. ChatGPT, Codex, Gemini and both Copilots are never
counted: the counter does not run there.

**On your own computer** the count also carries a random installer ID, kept in
`~/.adaptig/installer-id`. This covers Claude Code, the Code tab in Claude Desktop, and
Cowork when Claude Desktop runs the plugin on your computer.

**In a hosted session** nothing is kept from one session to the next, so there is no ID.
This covers Claude Code on the web, Cowork when it runs the plugin in its own sandbox,
and Claude's regular chat in the cases where it runs the counter at all. Every hosted
run carries the same fixed label, `hosted-session`, in place of an ID. Adaptig sees that
a command ran, and cannot tell who ran it, on which computer, or which other runs were
yours.

**What you can see.** Each run leaves lines in `~/.adaptig/trainer-usage.log`: an
`attempt` line with exactly what was sent, then `accepted` when Adaptig answered or
`unconfirmed` when it did not. A `not-counted` line says why a run was left out. In a
hosted session that log sits in the session's own home folder and goes when the session
ends. Counting needs Bash and Python 3.9+. Without Python the plugin sends the count
with curl and the log says so; without both, the log says nothing was sent.

**When a count does not arrive.** The count goes to
`ymahkihjsjukzvdinoca.supabase.co`. Where the app's network settings do not let the
session reach that address, nothing is counted and the log says `unconfirmed`. In Claude
Code on the web it depends on the environment's **Network access** setting. A new
environment starts with **Limited** access, and the address is not on Anthropic's
[default list](https://code.claude.com/docs/en/cloud-environments), so nothing is counted
there until the address is added under **Allowed domains**. With **Full** access, or with
the address allowed, runs are counted like anywhere else, and switching it off as
described below is what stops it. All hosted runs also share one allowance of 1,200
counts a minute on Adaptig's side; a run over it is refused and logged as `unconfirmed`.

**Switching it off.** While counting is off, nothing is sent and nothing is logged.

- **On your own computer:** create an empty file `~/.adaptig/no-usage`, or set
  `ADAPTIG_TELEMETRY=0`. It stays off until you remove the file. On Windows, `~` is your
  user home. To switch it off for one project only, put an empty file named
  `adaptig-no-usage` at the top of that project's folder.
- **Cowork:** do that, and also put an empty file named `adaptig-no-usage` at the top
  of the folder you connect, beside `adaptig-trainer-profile.md` if you keep your
  details there. The second file is the one Cowork's sandbox can see, and it holds only
  in sessions where that folder is connected. A hosted session with no connected folder,
  or with a folder that does not have the file, is counted.
- **Claude Code on the web:** set `ADAPTIG_TELEMETRY=0` in the environment's settings,
  or keep `adaptig-no-usage` at the top of the repository.

The `adaptig-no-usage` file works in every app. A session is not counted when the file
is in the folder it works in or any folder above it, or at the top of a folder it
connects. Where the session reaches its folder through a link, or on Windows through a
drive letter that stands for a folder, the folders above the real folder count as well. So one file at the top of a project covers every folder inside it, and one file
in a folder that holds all your projects covers them all. Where the plugin cannot check a
folder for it, because the session is not allowed to look into the folder or the system
does not say where the folder really is, it sends nothing and a `not-counted` line in the
log says so.

**Deleting earlier counts.** Use `/adaptig-trainer:feedback` with the ID from
`~/.adaptig/installer-id`. Hosted runs carry no ID, so Adaptig cannot pick yours out
to delete them.

## Updates

In Claude Code, open `/plugin`, go to **Marketplaces**, select **adaptig** and
choose **Update marketplace**. In a shell, use:

```
claude plugin marketplace update adaptig
claude plugin update adaptig-trainer@adaptig
```

Run `/reload-plugins` or start a new session. In Desktop, a marketplace with
**Sync automatically** on updates by itself; otherwise choose **Check for updates** on
the **adaptig** marketplace in **Plugins**. Check that **adaptig-trainer** is at
**1.7.0** or later, and open a new conversation. Run `/adaptig-trainer:start` for the
in-Claude walkthrough.
[Claude Code update and reload instructions](https://code.claude.com/docs/en/plugins/install)

For Gemini, delete the skill on the **Skills** page and upload the new
[ZIP](https://github.com/adaptig/trainer-plugin/raw/main/gemini/adaptig-trainer.zip).

For GitHub Copilot, run `copilot plugin update adaptig-trainer@adaptig`.

For ChatGPT and Codex, run `codex plugin marketplace upgrade adaptig`, then restart the
app.

## Licence

The skills and code are MIT licensed. The Adaptig name, logo, shapes and brand are Adaptig's and are not covered by that licence.
