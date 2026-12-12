<p align="center"><img src="assets/logo.svg" alt="ghosted" width="720"></p>

**Who actually texts first?**

Export a WhatsApp chat, run one command, get the receipts: who starts conversations, who double-texts, who replies in 5 minutes and who replies on geological time, who sends the 2am messages, who apologises, who always gets the last word, and the longest silence in the chat's history, with who broke it.

![Example card](examples/ghosted-card.svg)

## Privacy, first and properly

**Nothing is stored on any server, because there is no server.**

- This is a single local Python file. It has no backend, no account, no telemetry, no analytics and no network code at all. There is literally nowhere for your chat to go.
- Your export is read into memory on your machine, counted, and forgotten when the command exits. Nothing is uploaded, stored, logged, cached or seen by the author or anyone else.
- The only file it ever writes is a card, and only if you explicitly pass `--card`.
- Do not take this on faith: the whole tool is one readable file, and the test suite includes a check that fails if any network or subprocess code ever creeps in. Run it offline on a plane. It works exactly the same.

Your chats are yours. This tool just counts them in front of you.

## Run it

In WhatsApp: open a chat, tap the name, **Export chat**, **Without media**. You get a `.txt` file. Then:

```bash
git clone https://github.com/muditgauniyaal/ghosted
cd ghosted
python3 ghosted.py path/to/chat.txt
```

Or install it:

```bash
pipx install git+https://github.com/muditgauniyaal/ghosted
ghosted chat.txt
```

Python 3.10+, zero dependencies. Try it on the fictional demo first:

```bash
python3 ghosted.py examples/demo-chat.txt
```

```text
  👻 GHOSTED  -  27 messages, 2026-12-01 to 2026-12-11 (10 days)

  Verdict: Alex is doing the chasing, and Sam replies on geological time

  Alex
    Messages      █████████████░░░░░░░ 18 (67%)
    Starts chats  8   Last words 2   Double-texts 9
    Median reply  5 min   Avg length 5.9 words
    2am messages  2   Questions 6   Sorries 1

  Sam
    Messages      ███████░░░░░░░░░░░░░ 9 (33%)
    Starts chats  2   Last words 8   Double-texts 0
    Median reply  3.5 hrs   Avg length 2.1 words
```

Alex and Sam are fictional. Every example in this repo is.

## What it counts

Per person: message share, conversations started, last words, double-texts, median reply time, average message length, 2am messages, questions asked, sorries, media sent, deleted messages. Plus the longest silence and who broke it.

A "new conversation" means 6+ hours of silence by default. Change it with `--gap-hours`. Android and iOS export formats are both supported, including multiline messages; ambiguous dates default to day-first, override with `--date-order mdy`.

```bash
ghosted chat.txt --markdown     # shareable report
ghosted chat.txt --json         # machine-readable
ghosted chat.txt --card me.svg  # shareable SVG card (only file it ever writes)
ghosted chat.txt --gap-hours 12 # stricter definition of a new conversation
```

Group chats work too, you get the same table per person.

## Tests

```bash
python3 -m unittest discover -s tests
```

## Disclaimer

Provided "as is", without warranty of any kind. This is a small open-source tool for information and entertainment. Message counts are statistics, not a measure of anyone's feelings, worth or intentions, and the author is not responsible for anything that follows from using it: not for decisions you make, conclusions you draw, conversations you start, data you lose, or outcomes of any kind. You use it entirely at your own risk. Be kind with the receipts.

## Support

If this was useful or made you laugh, there is a tip jar at [ko-fi.com/muditgauniyaal](https://ko-fi.com/muditgauniyaal).

MIT. Roast responsibly.
