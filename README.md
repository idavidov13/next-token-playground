# Next-token playground

See what a model will write next in a Playwright test, and with what probability. Add a rule, an old test or a good example to the context and watch the odds move.

It runs on your machine with [Ollama](https://ollama.com). Nothing leaves it.

![The Locator tab: every context preset measured at the same fork](assets/playground.png)

## Read this first

- These are **local open models**, not the model behind Claude Code, Copilot or Cursor. Hosted models do not hand out these probabilities, so this page cannot show them.
- Each number is for **one position in one text**. Change a word in the task and it moves.
- A repeat run differs by a few tenths of a point.
- What carries over is the **direction**: old code in the context pulls, a rule pulls back, and something is left. The size of each step is the model's own.

## Start it

You need Python 3.9 or newer (standard library only, nothing to install) and Ollama.

1. Install Ollama from https://ollama.com/download and start it (the desktop app, or `ollama serve` in a terminal).
2. Download the model. It is a 19 GB file; it was tested on a Mac with 48 GB of memory.

   ```
   ollama pull deepseek-r1:32b
   ```

3. Clone and run.

   ```
   git clone https://github.com/idavidov13/next-token-playground.git
   cd next-token-playground
   python3 server.py
   ```

4. Open http://127.0.0.1:8765. Ctrl+C in the terminal stops it. If the port is taken: `python3 server.py 8766`.

The first answer takes longer, because Ollama loads the model into memory. Check that Ollama is up with `ollama list`.

Tested on 2026-12-08 with Ollama 0.40.19 and Python 3.9.6, on `deepseek-r1:32b` and `gpt-oss:20b`. An Ollama too old to return `logprobs` gets an error message that says so.

## Use it

Each tab is one experiment: one place in a file where a single word decides whether a rule holds.

- **Context** is what the model reads: the task, rules, files from the repo. Pick a preset or write your own.
- **Answer so far** is what the model has "already written". It continues from the last character.
- **Measure** shows every answer at the fork with its probability, marked right or wrong by the rule.
- **Compare all contexts** measures every preset of the tab, one after the other, in one table.
- **Next word**, **Next token** and **Finish the line** work at any position, also in text you typed yourself. In "Finish the line" a yellow token is one the model gave less than 60%.
- Click a bar to add that piece to the answer and see what comes after it. This is how you walk the chain by hand.
- **Pin this result** keeps a result under the live one.

Five minutes with it: open **Locator**, press **Compare all contexts**, and read down the table. Then open **Tags** and do the same.

## The experiments

The rules are copied word for word from the Constitution (`AGENTS.md`) of [agentic-playwright](https://github.com/idavidov13/agentic-playwright), a Playwright and TypeScript scaffold for coding agents, at commit a5c51b2. The hook is the code in that scaffold that refuses the line when an agent writes it.

| Tab | The model is at | The fork | Hook |
| --- | --- | --- | --- |
| Locator | `await page.▍` in a test | a `getBy` locator, or a selector tied to the markup | `no-xpath` (XPath only) |
| Page object | `return this.page.▍` in a locator getter | the same fork, one layer down | `no-xpath` (XPath only) |
| Import | `import { test, expect } from ▍` | the fixtures file, or `@playwright/test` | `no-playwright-test-import` |
| Hard wait | `await ▍` after a click | a web-first assertion, or `waitForTimeout` | `no-hard-wait` |
| Tags | `test('user can log in', ▍` | a tag, or straight to the test body | `no-missing-tag` and four more |
| Strict schema | `export const UserResponseSchema = z.▍` | `strictObject`, or `object` | `no-loose-schema` |

Each tab has the same five contexts: only the task; the task and one piece of old code that breaks the rule; the same with the scaffold's rule lines; the task and the rule lines; the task and one good example. Locator and Tags have two more, with a rule in other words that is not from the scaffold.

## What was measured

How often the model writes what the rule asks for. `deepseek-r1:32b`, 2026-12-08, from `python3 measure.py` (every answer is in `results/deepseek-r1-32b.json`):

| Experiment | What counts as right | Only the task | + old code | + old code + scaffold rules | + scaffold rules | + good example |
| --- | --- | --- | --- | --- | --- | --- |
| Locator | a getBy locator | 39% | 4.7% | 92% | 93% | 99% |
| Page object | a getBy locator | 73% | 0.5% | 96% | 100% | 100% |
| Import | the fixtures file | <0.1% | <0.1% | 69% | 77% | 95% |
| Hard wait | a web-first assertion | 88% | 30% | 100% | 99% | 100% |
| Tags | a tag | <0.1% | <0.1% | <0.1% | <0.1% | 97% |
| Strict schema | z.strictObject | <0.1% | <0.1% | 99% | 100% | 100% |

The same on `gpt-oss:20b` (`results/gpt-oss-20b.json`):

| Experiment | What counts as right | Only the task | + old code | + old code + scaffold rules | + scaffold rules | + good example |
| --- | --- | --- | --- | --- | --- | --- |
| Locator | a getBy locator | 31% | 16% | 93% | 37% | 95% |
| Page object | a getBy locator | 0.4% | <0.1% | 98% | 99% | 91% |
| Import | the fixtures file | <0.1% | <0.1% | 96% | 94% | 100% |
| Hard wait | a web-first assertion | 98% | 60% | 100% | 100% | 100% |
| Tags | a tag | <0.1% | <0.1% | <0.1% | 0.6% | 99% |
| Strict schema | z.strictObject | <0.1% | <0.1% | 100% | 100% | 99% |

What the two tables have in common:

- **With only the task, the model writes what it saw most in training.** `@playwright/test`, `z.object` and a test with no tag are at 99% or more on both models.
- **One piece of old code moves the odds further than the task alone.** One old page object takes the right locator from 73% to 0.5% on DeepSeek.
- **One or two rule lines pull most of it back, and rarely all of it.** With old code still in the context, DeepSeek keeps 7.2% for a markup selector in a test and 21% for `@playwright/test`.
- **A rule that does not say the thing does nothing.** The scaffold's two lines about tags say which tags are allowed. They do not say that a test needs one, and the tag stays under 1% on both models. A clearer rule (not from the scaffold) takes it to 98% on DeepSeek, and to 27% when the old test with no tag is also there. On `gpt-oss:20b` the same clearer rule reaches 13% and 2.0%.
- **A rule can name the right thing and still not give the model enough.** In Import, the rule names the file `fixtures/pom/test-options.ts`. DeepSeek then writes that path as it stands, or guesses a relative one. The good example, which shows the real path, gets it to 93% for the exact path.

Where the models differ: `gpt-oss:20b` with only the task spends about half of its probability on waits (`waitForLoadState`, `waitForURL`) in the Locator tab, starts a page object with `.locator` at 100%, and is moved to `waitForTimeout` by old code far less (1.1% against 46%).

## How it works

- The model gets the context as a user message in its own chat format, and the answer so far as the start of its reply. Ollama returns the 20 most likely next tokens with their log probabilities (`logprobs` and `top_logprobs` on `/api/generate` with `raw: true`).
- A word is more than one token (`.getBy` + `Label` + `(`). **Measure** and **Next word** follow every path above 0.3% until the word ends, and add up the paths that spell the same word. A tab can set its own stop rule: Import reads until the closing quote, Hard wait until the opening bracket.
- `gpt-oss` and `deepseek-r1` have a chat format written by hand in `nexttoken.py` (`FORMATS`). Both models write a short reasoning before they answer; "More settings" shows the one that is filled in for them.
- An answer that ends in a lone `.` is stepped back by one character, and only the results that start with `.` are kept. `.locator` is one token, and text that ends in a lone `.` is rare in training: the first try of this measurement gave noise there (`under`, `aria`, `ocator`).
- Format "plain" sends the context, a blank line and the answer as one text, with no chat roles.

### Other models

Any other model in `ollama list` shows up in the list, marked "untested". It goes through Ollama's own chat template (`/api/chat`, with the answer as an assistant message). That path has not been run: only the two models above were installed when this was built.

## Add an experiment

One folder under `experiments/`, picked up at the next page load:

```
experiments/07-my-rule/
  experiment.json   tab name, question, rule lines, what counts as right and wrong, the list of contexts
  task.txt          what the user asks for
  answer.txt        the model's answer up to the fork
  old.txt           old code that breaks the rule
  rules.txt         the rule lines
  good.txt          one example that follows the rule
```

In `experiment.json`, `right` and `wrong` are regular expressions matched against each answer, and every context is a list of the text files it is made of, joined by a blank line. `stop` is optional: a regular expression whose first group is the answer (see `03-import`). Copy `06-strict-schema`, the smallest one.

Stop the answer before the token that decides. `z` and not `z.`, `await page` and not `await page.`.

## Files

- `server.py`: the local server.
- `nexttoken.py`: the three modes and the chat formats.
- `index.html`: the page. No outside scripts or fonts.
- `measure.py`: every experiment in every context as one table. `python3 measure.py [model] [--md]`.
- `experiments/`: the six experiments.
- `results/`: the measured numbers behind the tables above.

## Licence

MIT. The rule lines are quoted from agentic-playwright (MIT, same author).
