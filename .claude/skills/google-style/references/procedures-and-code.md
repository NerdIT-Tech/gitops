# Procedures and code

Use this file for steps, commands, code samples, and placeholders.
Each section names its guide page under `https://developers.google.com/style/`.
The examples use a made-up command, `tool`, so the rules stay language agnostic.

## Procedures (`procedures`)

### Introduce the procedure

- Before the steps, say what the reader needs: access, software, or values to collect.
- Introduce the steps with an imperative sentence, unless the heading already says enough.
  - Recommended: "To rotate the key, do the following:" or "Rotate the key:"
  - Not recommended: "To rotate the key:"
- Write a single-step procedure as a plain sentence: "To clear the log, click **Clear**."
- Document one way to do the task, the shortest one that every reader can use. Put a second method under its own heading or page.
- Don't repeat a procedure that exists elsewhere. Link to it.

### Write each step

- Use one action per step, and start it with an imperative verb. Use complete sentences.
- Combine menu clicks into one step: "Click **File > New > Document**."
- Put the location before the action: "In the console, go to the **Keys** page."
- Put the goal before the action: "To start a new document, click **File > New**."
  - If a goal makes a required step look optional, use a colon instead: "Sort the rows by date: click the **Date** column."
- Put the action first and then its result or reason, in the same step: "Store the private key in a safe place. You need it later."
- Begin an optional step with "Optional:", not "(Optional)".
- Number sub-steps with lowercase letters, and sub-sub-steps with lowercase Roman numerals.
- When a procedure spans several headings, restate the location in the first step under each heading.
- Don't write "above", "below", "please", or "run the following command". Say what the command does.
  - Recommended: "To list the keys, use the `tool keys list` command:"
  - Not recommended: "Please run the following command:"

### Order a step that has a command

1. State the action.
1. Show the command.
1. Explain the placeholders.
1. Explain the command further, if needed.
1. Show the output, if needed.
1. Explain the output in a separate paragraph, if needed.

## Code samples (`code-samples`)

- Introduce every sample with a sentence. End it with a colon if the sample follows directly, or a period if something comes between.
- Follow the indentation rules of the sample's own language. With no other rule, use two spaces.
- Wrap lines at 80 characters.
- Show omitted code with a comment in the sample's language, not with `...`.
- Don't make a sample with an omission copyable as if it were complete.
- Keep samples correct and runnable. A sample the reader can't run teaches the wrong thing.

## Command-line syntax (`code-syntax`)

- Mark syntax elements consistently:
  - Square brackets for optional arguments: `[--verbose]`
  - Braces with pipes for a required choice: `{start|stop}`
  - An ellipsis for an argument that can repeat: `FILE ...`
- Don't include a shell prompt such as `$` in commands the reader copies.
- Split a long command across lines with the shell's line-continuation character, and indent the continued lines.
- Show the command's output in its own block, separate from the command.

## Placeholders (`placeholders`)

- Write placeholders in uppercase with underscores: `KEY_NAME`, `PROJECT_ID`.
- Use descriptive names. Don't use single letters, `xxx`, or possessives such as `MY_` or `YOUR_`.
- In Markdown running text, put the placeholder in code font and italics: *`KEY_NAME`*. Inside a code block, plain uppercase is enough.
- Explain every placeholder after its first block.
  - For one placeholder, write one sentence: "Replace `KEY_NAME` with the name of the key that you created."
  - For two or more, introduce a list with "Replace the following:", in the order they appear. Format each item as the placeholder, a colon, and a lowercase description.

Here is a complete example:

````markdown
To create a key, use the `tool keys create` command:

```sh
tool keys create KEY_NAME --region=REGION
```

Replace the following:

- `KEY_NAME`: the name for the new key
- `REGION`: the region to store the key in, such as `west-1`
````
