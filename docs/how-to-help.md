# Voice Q&A spike: how to help in 15 minutes

> **Travis is away from 2026-10-16.** Wherever this says "me", a teammate takes his part: see [While Travis is away](HANDOFF.md#while-travis-is-away) in the handoff.

No code and no setup. Pick one of the three jobs below, or more than one.

## What this is

I've been building a small backend on the side. A mechanic with busy hands asks a question out loud and gets a short answer pulled only from the shop's own documents. It sits behind three of our brainstorm ideas: *Voice-to-Training Notes*, the *Natural-Language Technical Publication Assistant* and *Glance-and-Go Instructions*.

To find out whether it works, it needs realistic questions it has never seen. Right now almost every question in the test set was written by me or by an AI model, and that's the weakest part of the whole thing. Yours would fix it.

**One rule first: please don't open the `corpus/` folder in the repo until you've done job A.** The point of A is questions from someone who hasn't read the documents. If you've already read them, skip A and do B or C.

## A. Write 5 to 10 questions (15 minutes)

Picture yourself as a mechanic in a small shop, halfway through a job, hands dirty. The shop keeps the 16 documents listed below. You know only their titles. Write what you'd ask out loud.

- Ask what you'd need in the middle of the job: a number, a tool, an order of steps, a safety risk, a reason why.
- Use your own words, and guess freely. You can't know what the documents say, and a question that turns out to have no answer is just as useful as one that does.
- If the document is for one vehicle, say which: "on the Tarn" or "on the Larch". Both vehicles are made up.
- Spread your questions over a few different documents.
- One question per line. Spelling and grammar don't matter.

These three are about jobs we don't have documents for. They're only here to show the style:

- which way does the wiper blade clip face
- do i need to unplug anything before i pull the headlight
- why does the new bulb say not to touch the glass

**The documents**

- **Tarn sedan:** Front brake pad replacement; Rear brake pad replacement; Engine oil and filter change; 12-volt battery replacement; Alternator replacement; Brake fluid flush; Coolant drain and refill
- **Larch pickup:** Front brake pad replacement; Rear brake shoe replacement; Engine oil and filter change; Engine air filter replacement; Automatic transmission fluid drain and fill
- **All vehicles:** Shop-wide safety rules; Shop waste and disposal; Two-post lift operation; Asbestos-Automotive Brake and Clutch Repair Work

Send them to me in the chat or as a text file.

## B. Check 20 answers (15 minutes)

First you give me a word, any word. It picks which 20 questions you get, so I can't hand you the easy ones. I send you those 20, each with the passage that's marked as its answer. You tell me which are wrong: the passage doesn't really answer the question, or you can see that a different passage should have been picked.

If you're doing A as well, do A first. B shows you the documents.

## C. Record a few spoken questions (10 minutes)

Read only the title list above. Record yourself asking 3 to 5 questions in your phone's voice memo app, the way you'd say them with your hands busy. Put a number or a part name in most of them ("is it the 18 or the 21 millimetre socket"). Background noise is welcome.

Send me the audio and the words you said. The recordings stay on my laptop and are transcribed there. They don't go to any AI service.

## Questions you might have

**Is this our final idea?** No. It's a side experiment, and it doesn't decide anything about which idea we pick.

**Are the documents real?** Fifteen are invented for an imaginary shop, and every number in them is made up. One is a real OSHA safety bulletin about asbestos in brake dust.

**Why can't I read the documents first?** People who've read a document reuse its words without noticing, and then plain keyword search looks smarter than it is. I ran that check on my own first ten "reworded" questions and seven of them failed.

**What happens to my questions?** They go into the test set marked as written by a teammate, so we can see whether the system does worse on a person's questions than on an AI's.

**What have we learned so far?** On the new test set, plain keyword search puts the right passage first only 40% of the time. On the first small set it was 85%. So the easy version of this problem is gone, which is what we wanted.

**By when?** Before I lock the test set. I'll say when in the chat.

**Where's the rest?** `README.md` and `docs/HANDOFF.md` in the repo.
