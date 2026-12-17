---
name: google-style
description: Write and review prose against the Google developer documentation style guide (developers.google.com/style). Covers voice, tense, person, sentence structure, global audience, headings, lists, links, code in text, placeholders, procedures, UI text, numbers, dates, dashes, notices, and the word list. Language and tool agnostic. Use when drafting, editing, or reviewing any prose a person reads, such as docs, READMEs, ADRs, skill files, code comments, commit messages, PR descriptions, issues, and replies, or when asked to "apply Google style" or "check the writing".
---

# Google technical writing

This skill applies the [Google developer documentation style guide](SOURCE.md) to anything you write for a reader.
The rules here are paraphrased and hold for any programming language, tool, or product.
They are defaults, not laws: when a project's own style guide disagrees, the project wins.
If you break a rule on purpose, the reason must be clear from context.

## Route by task

The core rules in this file cover most writing.
For depth, load only the reference that matches the task:

| You are writing or checking... | Load |
|---|---|
| Tone, person, voice, tense, sentence structure, or text for translation | [references/voice-and-grammar.md](references/voice-and-grammar.md) |
| Headings, lists, links, numbers, dates, dashes, notices, code font, or UI names | [references/formatting.md](references/formatting.md) |
| Steps, commands, code samples, or placeholders | [references/procedures-and-code.md](references/procedures-and-code.md) |
| Whether a specific word is allowed | [references/word-list.md](references/word-list.md) |

## Core rules

These rules follow the guide's own highlights page.

### Tone and content

- Be conversational and friendly, but not frivolous. Skip jokes, idioms, and exclamation points.
- Don't announce future features or plans.
- Write for a global audience: short sentences, plain words, and one meaning per word.
- Use descriptive link text that makes sense out of context. Never use "click here" or a bare URL.

### Language and grammar

- Address the reader as "you". Don't use "we" or "let's" for what the reader does.
- Use active voice, so the reader knows who does what. Use passive voice only when the actor doesn't matter.
- Use present tense. Avoid "will" and "would" unless an event really happens later.
- Put conditions before instructions: "To save the file, click **Save**." "If the field is empty, the service skips it."
- Use standard American spelling and punctuation.

### Formatting and organization

- Use sentence case for titles and headings. Start task headings with a base verb ("Create a key", not "Creating a key").
- Use numbered lists for sequences, bulleted lists for other items, and description lists for term-and-meaning pairs.
- Introduce each list or procedure with a complete sentence.
- Use serial commas: "keys, values, and labels".
- Put code-related text in code font, such as file names, commands, and values. Put UI element names in **bold**.
- Write dates unambiguously, such as "March 14, 2026" in text or `2026-03-14` where space is tight.

### Words to cut

Cut or replace these on sight. The [word list](references/word-list.md) gives the rest.

| Instead of | Write |
|---|---|
| please, simply, just, easy, obviously | omit the word |
| e.g., i.e., etc. | for example, that is, and so on (or rewrite the list) |
| in order to, utilize, leverage, via | to, use, use, through or by using |
| allows you to, enables you to | lets you |
| will (for current behavior) | present tense |
| should (for a requirement) | must, or the imperative |
| since or as (meaning "because") | because |
| once (meaning "after") | after |
| above, below (for page position) | preceding, following |
| click on | click |
| whitelist, blacklist, master, slave | allowlist, denylist, primary, replica |

## Self-check before you send

Read the draft once against this list. Fix each miss before you send it.

1. Is each sentence active, in present tense, and addressed to "you"?
2. Does each condition or goal come before its instruction?
3. Is each sentence short enough to read aloud in one breath?
4. Did you cut the words in [Words to cut](#words-to-cut)?
5. Are headings in sentence case, with no `-ing` opening on task headings?
6. Does every list and procedure have a complete introductory sentence?
7. Are code items in code font, UI names in bold, and placeholders in `UPPER_SNAKE_CASE`?
8. Does every link have descriptive text?
9. Are em dashes unspaced (like—this), and ranges written with a hyphen (5-10)?
10. Are numbers zero through nine spelled out, except for versions, technical quantities, and units?

## Review procedure

When you review someone else's prose, report findings instead of rewriting silently.
Use this format, one finding per line, most serious first:

```text
FILE:LINE: RULE: what is wrong. Suggested: "rewritten text"
```

For example:

```text
docs/setup.md:12: active voice: "The key is created by the tool." Suggested: "The tool creates the key."
```

Rank issues that change meaning or block a reader first. These include wrong steps, ambiguous pronouns, and missing conditions.
Put grammar and formatting after them, and word choice last.
