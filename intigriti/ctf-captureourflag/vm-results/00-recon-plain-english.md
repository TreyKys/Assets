# Capture Our Flag — what we found, in plain English

## The short version

I tried to look at the app from the outside, politely and slowly, exactly the way the
rules asked. Every single page I asked for — the homepage, robots.txt, even a page I made
up that definitely doesn't exist — gave back the exact same "Forbidden, you don't have
access" page. Same page, every time, byte for byte. So there's nothing to look at yet from
here. This isn't a dead end on the challenge — it's a locked front door, and the key is
probably on the real Intigriti site, not something I can get to from this recon VM.

## What this thing is

It's a web app hosted the same way intigriti's real platform is hosted (same hosting setup,
same visual styling, same error-page template) — but living on its own practice address
(`app.pwn.intigriti.rocks`) set up specifically for this hacking challenge. The challenge
is about getting at the "submission" data belonging to a specific project
(`FLAGPROJECT-MSH5B19R`) — think of it like a bug report that was filed, with some of its
contents locked away more tightly than others.

## Where the doors are

I can't actually say yet — and that's the finding. Normally the first thing you'd do is
load the homepage, see what app it's running, grab its code, and read through that code to
find every door (every URL it talks to, every button, every hidden feature). I couldn't get
past the front step: every door I knocked on gave back the same "you don't have access"
sign, instead of actually opening.

## Where the soft spots might be

Can't say yet either, for the same reason — I need to actually see the app before I can spot
where it looks fragile. What I *can* say: the "you don't have access" page I kept getting
isn't a boring generic error — it's dressed up exactly like intigriti's own app, meaning the
real app is there, just not answering right now for however I knock on the door.

My best guess at why: a lot of these challenge platforms don't actually turn the target "on"
for you until you click something like "Start Hacking" on the real site first — that click
often quietly unlocks your access (sometimes literally by handing your browser a special
cookie). I wasn't allowed to go check the real site myself (that's off-limits by the rules),
so this is something only you can check.

## The prize and the two ways to win

As described in the brief: there are two outcomes to going after the submission data.
- Get the **clear-text version** of the secret → the bigger prize (€51,337).
- Only manage to get the **locked/encrypted version** → the smaller prize (€25,668), because
  you proved you could reach the data but not unlock what's inside it.

I haven't seen enough of the app yet to say which of those is realistically reachable, or how.

## Angles worth trying first

Since I couldn't see inside the app, these aren't "weaknesses I found" — they're what to do
next:

1. **Check if the challenge needs to be "started" on the real Intigriti site first.**
   Most likely explanation for the blanket lockout — worth checking before anything else.
2. **If starting it sets a cookie, capture that cookie** and hand it to this VM, the same way
   you did with the KU Leuven session cookies — then recon can actually proceed.
3. **Once in, go straight for the app's JavaScript file(s).** That's where we'd expect to find
   the real list of doors (API addresses) the app uses, including however it fetches and
   shows a "submission."
4. **Look specifically for anything about AI/chat features in that code.** The challenge
   explicitly calls out an AI/LLM angle as in-scope, which is a strong hint the intended trick
   involves talking to an AI assistant in a clever way to get it to leak or fetch something it
   shouldn't.
5. **Once the data-fetching endpoint is found, watch for the word "encrypted" or "ciphertext"
   in what it returns** — that's almost certainly the dividing line between the two prize tiers.
