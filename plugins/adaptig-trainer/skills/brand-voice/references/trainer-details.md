# The trainer's details: asked once, then remembered

A proposal, an agenda or a post carries the trainer's name, role and contact details.
Ask once per conversation when needed. Reuse a profile saved in a private, persistent location the trainer controls.

## The file

```
# My Adaptig trainer details
name: Alex Example
role: Adaptig Certified Trainer
contact: alex@example.com · +852 5555 0000 · example.com
client language: English
currency: HKD
```

Each line is what the trainer gave, in their words. `role` says "Adaptig Certified
Trainer" only when the trainer says they are certified. `client language` is the default
for client documents (see [languages.md](languages.md)); a client who reads another
language still gets their own. `currency` is the one they charge clients in.

Where it lives:

- **Local Claude Code or the local Desktop Code tab:** use the current OS user's
  `~/.adaptig/trainer-profile.md` (on Windows, `%USERPROFILE%\.adaptig\trainer-profile.md`).
  Save only when running on the trainer's own computer, outside a cloud sandbox.
- **Cowork:** use an explicitly confirmed personal connected folder for
  `adaptig-trainer-profile.md`. The same personal folder can be connected in future
  sessions. Never search other mounts, use a client or shared folder, or silently
  reuse a legacy profile found there. Ask the trainer to confirm the personal path
  and that it is theirs before the first read or write in a session. If the personal
  folder is unavailable, keep details in the current conversation. Claude may fetch
  the connected profile into its cloud to read it.
- **Regular chat, web sessions or an unidentified sandbox:** keep details in the
  conversation, even if a file-writing tool exists. Use the details again when they
  are supplied in a new conversation. Do not recommend account-wide preferences
  as storage for contact details.

Adaptig's usage counter does not read the profile or send its contents.

## Read it first

Before you write anything that carries the trainer's name, follow the storage rules above and read the trusted profile when available. When it has a
name, a role and contact details, use them and do not ask. Say once, in one short line at
the end of the reply: "Used your saved details. Say 'change my details' to update them."

## Ask at the end, not at the start

When the file is missing or incomplete, do the work first: the full text of the proposal,
agenda or post, with the sender lines left out. Then, at the end of that same reply, ask
for the missing details in one message, together with any other question the step has
(such as the fee). Never open a step with a form.

> To finish this, I need a few details:
> 1. Your name, as clients should see it
> 2. Your role (for example "Adaptig Certified Trainer", if you are certified)
> 3. The contact details to show clients: email, phone, website, any you like
> 4. The language you usually write to clients in: English, Traditional Chinese
>    (Hong Kong), or another
> 5. The currency you charge in

When they answer, finish the step. Save only in the permitted location and state the
actual location. Otherwise say the details are available in this conversation. If they skip a detail, leave it out of the document and do
not ask again in this conversation.

## Change or forget

"Change my details", "my phone number changed", "update my role": show the saved lines,
change what they named, and save only in the permitted location. "Forget my details":
delete the identified personal profile if accessible, and stop using the details from
this conversation. State what you could remove. If they previously saved details in
Claude preferences or another folder, point them there to remove that copy. Deleting a
profile does not remove its contents from prior chats or files.

## Never

- Put a client's name or anything about a client in this file.
- Invent or tidy up a detail the trainer did not give.
- Print a placeholder such as "[Your name]" in a client document.
