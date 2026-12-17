# Voice and grammar

Use this file for tone, person, voice, tense, sentence structure, and writing for a global audience.
Each section names its guide page under `https://developers.google.com/style/`.

## Tone (`tone`)

- Sound like a knowledgeable friend who respects the reader's time. Don't sound like a lecture or a sales pitch.
- Don't be frivolous. Avoid humor, idioms, pop-culture references, and exclamation points.
- Don't tell the reader that something is easy or simple. If it isn't easy for them, you have made it worse.

## Person (`person`)

- Address the reader as "you" and "your". Don't write "we", "our", "us", or "let's" for what the reader does.
  - Recommended: "The following sections describe how you create a project."
  - Not recommended: "Let's create our project."
- Use the imperative for instructions; "you" is implied: "Click **Submit**."
- Use third person for what software or an end user does: "The service returns an error."
- Use "user" only for a person who uses what the reader builds, never for the reader.
- "We" is fine for the organization that wrote the text, when the antecedent is clear: "Contact us if the error persists."
- Keep the same "you" throughout. A sentence near the start that names the audience helps.

## Voice (`voice`)

- Make the actor the subject.
  - Recommended: "The server sends an acknowledgment."
  - Not recommended: "An acknowledgment is sent by the server."
- Passive voice is acceptable when one of these is true:
  - You want to emphasize the object: "The file is saved."
  - You want to de-emphasize the actor: "Over 50 conflicts were found in the file."
  - The reader doesn't need to know the actor: "The database was purged in January."

## Tense (`tense`)

- Use present tense for how things behave.
  - Recommended: "The client retries three times."
  - Not recommended: "The client will retry three times."
- Use future tense only for an action that really happens later: "The file is archived the next time the backup runs."
- Avoid the hypothetical "would". State the condition and the result.
  - Recommended: "If you send an unsubscribe message, the server removes you from the list."
  - Not recommended: "You can send an unsubscribe message. The server would then remove you."
- Don't describe how a feature will work in a future release.

## Sentence structure (`sentence-structure`)

- Put the condition, goal, or location first, and then the instruction.
  - Recommended: "To delete the key, click **Delete**."
  - Recommended: "If the cache is empty, the service rebuilds it."
  - Not recommended: "Click **Delete** if you want to delete the key."
- Keep one idea per sentence. Split a sentence that has two "and" clauses or a long parenthetical.
- Put the subject and the main verb near the start.
- Use standard word order: subject, verb, object.
- Prefer positive statements. Write "Keep the file" instead of "Don't delete the file" where both are true.

## Global audience (`translation`)

The reader may use a translation tool or read English as a second language.

- Keep sentences short. Translations usually run longer than English.
- Use simple words: "start" for "commence", "so" for "consequently", "use" for "utilize" or "leverage", and "some" or "many" for "a number of".
- Avoid phrasal verbs where a single verb works: "uses" instead of "makes use of". "Set up", "sign in", and "log in" are accepted.
- Don't stack more than two nouns as modifiers. Rewrite "server certificate rotation policy settings" with prepositions.
- Put "only" directly before the word it limits: "Request only one token", not "Only request one token."
- Don't start sentences with gerunds. Write "You must configure the firewall before you deploy", not "Configuring the firewall is required before deploying."
- Keep helper words that prevent ambiguity:
  - Keep "that": "the rules that you defined", not "the rules you defined".
  - Write "and then" between actions: "Start the profiler, and then run the app."
- Qualify bare names with a noun: "the `config.yaml` file", "the `start` command".
- Replace an ambiguous pronoun with its noun. If "it" could mean two things, name the thing.
- Use one meaning per word. Don't use a word as a noun and a verb close together.
- Don't use contractions that are uncommon, such as "it'd" or "should've". Common ones such as "don't" and "isn't" are fine.
- Don't form plurals with an apostrophe: "VMs", not "VM's".
- Spell out abbreviations at first use: "certificate authority (CA)".
- Avoid culture-specific references: holidays, sports, and seasons. Write "in March" or "in Q1", not "in spring".
- Don't put new information only in an image. State it in text.

## Accessibility (`accessibility`)

- Don't rely on direction or color alone: avoid "the button on the right" and "the red text".
- Give every image alt text that says what the image shows, and why it's there.
- Use headings for structure, in order, without skipping levels.
- Make link text meaningful out of context, because screen-reader users jump between links.
