# Formatting

Use this file for headings, lists, links, code font, UI names, numbers, dates, dashes, and notices.
Each section names its guide page under `https://developers.google.com/style/`.

## Headings (`headings`)

- Use sentence case: capitalize the first word and proper nouns only.
- Start a task heading with a base verb: "Create an instance", not "Creating an instance".
- Write a concept heading as a noun phrase: "Migration to the new API".
- An `-ing` word is fine later in a heading ("Introduction to request tracing") or when nothing else fits ("Billing").
- Mark optional sections with a prefix: "Optional: Add a custom domain", not "Add a custom domain (optional)".
- Use one level-1 heading per page, and don't repeat it as another heading.
- Don't skip levels, and don't leave a heading without content under it.
- Don't number headings to show sequence ("Step 2: Configure..."). Their order shows it.
- Keep punctuation, links, and code out of headings. If a code item is unavoidable, add a noun: "The `init` command".
- To refer to the subsections that follow, write "the following sections", not "this section" or "these sections".

## Lists (`lists`)

- Choose the list type:
  - **Numbered**: steps or anything where order matters.
  - **Bulleted**: items in no particular order.
  - **Description**: terms paired with explanations.
- Introduce a list with a complete sentence. End it with a colon if the list follows directly, or a period if something comes between.
  - Recommended: "Use the **Submit** button for any of the following purposes:"
  - Not recommended: "Use the **Submit** button to:"
- Don't make a one-item list, except for a single-step procedure.
- Keep items parallel: all imperative sentences, or all noun phrases.
- Capitalize each item. End it with a period unless it's a single word, has no verb, or is only code or only a link.
- For run-in headings, bold the term and follow it with a colon: "**Cache**: stores responses for one hour." Don't use a dash.
- In a sentence, separate items with serial commas. Don't end a list with "etc." or "and so on". Say in the lead-in that the list isn't complete.

## Links (`cross-references`, `link-text`)

- Make link text short, specific, and meaningful out of context. Use the target's title or a description of it.
  - Recommended: "For more information, see [Rotate keys](...)."
  - Not recommended: "Click [here](...)." or "See [this document](...)."
- Don't use a URL as link text.
- Introduce a standalone link with "For more information, see..." or "For more information about TOPIC, see...". Use "see", and use "about" rather than "on".
- Link only when the target adds something. Put a short definition or two steps on the page instead of linking away.
- Don't link the same target twice on one page.
- Say when a link downloads a file (and name the file type) or jumps to a section on the same page.
- Keep punctuation outside the link, and don't put linked text in quotation marks.

## Code in text (`code-in-text`)

- Use code font for anything the reader types or the system shows: file names, paths, commands, flags, functions, classes, variables, environment variables, keys, values, data types, status codes, and output.
- Use ordinary font for product names, concepts, and URLs a reader visits in a browser.
- Don't inflect a code item. Put a noun after it and inflect the noun.
  - Recommended: "Send a `POST` request." "Call the `close` method."
  - Not recommended: "`POST` the data." "After `close`ing the file..."
- Write booleans in code font when you mean the literal value (`true`), and in ordinary font when you mean the condition ("if the check is true").
- Don't add quotation marks around code unless they're part of the code.
- Write status codes as number and name: `404 Not Found`. Use `4xx` for a range.

## UI elements (`ui-elements`)

- Put UI names in **bold**, spelled as they appear. If the label is all caps, use sentence case.
- Describe the goal when the element is obvious: "Refresh the page." Name the element when the reader must find it.
- Use the right verb:
  - **click** for buttons, links, and list items (never "click on")
  - **select** for options, checkboxes, and text; **clear** to uncheck
  - **enter** for text fields; **press** for keys; **tap** for touch screens
- Use "in" for dialogs, fields, menus, panes, and windows. Use "on" for pages, tabs, and toolbars.
- Show menu paths with angle brackets: **File > Settings**.
- Don't use the element name as a verb: "To save the settings, click **Save**", not "**Save** the settings."
- Write key names in full with uppercase letters: Control+S, Shift+Tab.

## Numbers (`numbers`)

- Spell out zero through nine. Use numerals for 10 and up.
- Always use numerals for versions, technical quantities, units, percentages, prices, step numbers, and any number in a sentence that also has a number of 10 or more.
- Don't start a sentence with a numeral. Spell it out or rewrite.
- Spell out ordinals: "third", not "3rd".
- Group digits with commas from four digits on: 1,024. Use a period for decimals and a leading zero below one: 0.5.
- Write ranges with a hyphen and no spaces: 5-10.
- Write percentages with no space: 75%.
- Write dimensions with a lowercase x and no spaces: 1920x1080.

## Dates and times (`dates-times`)

- In text, spell out the month, and use a four-digit year: "March 14, 2026". Add a comma after the year in mid-sentence.
- Abbreviate only when space is tight, such as in tables. Abbreviate the whole date without periods: "Sat, Mar 14, 2026".
- Avoid all-numeric dates. If you must, use ISO 8601 (`2026-03-14`), and in examples, choose a day above 12.
- Use the 12-hour clock with a space and capital letters: 3:45 PM, 3 PM. Use the 24-hour clock only when the system shows it.
- Avoid time zones unless they matter. If they do, spell out the zone and give the offset: "Pacific Standard Time (UTC-8)".
- Don't name seasons. Use months or quarters.

## Dashes and punctuation (`dashes`, `commas`)

- Use an em dash (—) for a break in a sentence, with no spaces around it.
- Don't use an en dash. Use a hyphen or "to" for ranges.
- Don't use a spaced hyphen or dash to join a term and its description. Use a colon: "Example: a short sentence."
- Use serial commas.
- Use American punctuation: periods and commas go inside quotation marks, except when the quoted text is code or literal input.

## Notices (`notices`)

- Write the content as plain text first. Turn it into a notice only if it sits outside the main flow.
- Use notices sparingly, and never two in a row or one inside another.
- Don't put essential information in a notice. Readers skip them.
- Choose the type:
  - **Note**: a relevant aside the task doesn't need. Not for prerequisites, steps, or results.
  - **Caution**: proceed carefully, such as when a setting is too broad.
  - **Warning**: an action that can lose data, cost money, or create a security risk.
- Put a prerequisite before the step that needs it, not in a note.
