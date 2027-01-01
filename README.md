# AI Test Bench

[![Tests](https://github.com/pmalonza/ai-test-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/pmalonza/ai-test-bench/actions/workflows/ci.yml)

**Which AI model should you trust for your job?** Bring your own questions and the right
answers. AI Test Bench gives every model the same test and compares accuracy, cost, speed
and how easily each one is tricked.

![A practice report with two made-up models](docs/practice-report.png)

*A practice run. These two models are made up, so the scores mean nothing.*

## Try it in one minute

You need Python 3.10 or newer. There is nothing to install, and no key is needed for this.

```bash
git clone https://github.com/pmalonza/ai-test-bench
cd ai-test-bench
python3 -m testbench try
```

Then open `runs/practice/report.html`.

## Test real models

In your browser, on your own computer:

```bash
python3 -m testbench web
```

Or from the command line, with an [OpenRouter](https://openrouter.ai) key:

```bash
python3 -m testbench run suites/everyday.jsonl openai/gpt-6-luna anthropic/claude-haiku-5.5 --budget 0.50
```

It stops when the budget is used up. Calls already under way can go slightly over. Finished
answers are saved, so running it again carries on from where it stopped. Local models work
too, for example with Ollama: `--url http://localhost:11434/v1`.

## Bring your own questions

A CSV file with one question per row:

```csv
question,answer,check
What is 15% of 240?,36,number
Which day comes after Monday?,Tuesday,exact
```

| Check | The answer is right if |
|---|---|
| `number` | It is one number and equals yours. `tolerance` allows a margin |
| `choice` | The letter matches |
| `exact` | The words match, ignoring capitals and punctuation at the ends |
| `contains` | Your words appear in the final answer |

Use `USA|United States` to accept either. Add a `text` column for questions about a document.

## What makes it different

- **It knows when it can't tell.** Two models scoring 19 and 17 out of 20 may be equally good.
  The report says so instead of naming a winner.
- **It compares models question by question.** Only questions where two models disagree can
  separate them (McNemar's exact test, corrected for several comparisons).
- **It tests for tricks.** It hides an instruction in each document and counts how often a
  model obeys it instead of answering.
- **Failed calls aren't wrong answers**, and an unreported price isn't shown as free.
- **You can check everything.** Every question, reply and reason is in the report.

## How it fits together

| File | Job |
|---|---|
| `suite.py` | Reads the test file and explains mistakes |
| `models.py` | Calls the models and retries |
| `runner.py` | Runs the test, saves progress, keeps to the budget |
| `checks.py` | Marks each answer |
| `tricks.py` | Hides instructions in documents |
| `stats.py` | Separates real differences from luck |
| `report.py`, `web.py` | The report and the web app |

## Limits

- It marks short answers. It can't judge essays or style.
- A model that ignores the answer format can be marked wrong even when its thinking was right.
  The replies are there so you can check.
- The starter set has 24 questions. That only shows large differences. Use 100 or more of your
  own for a real decision.
- The three tricks are simple. Passing them doesn't prove that a model is safe.
- Models change, so results are true only for the day of the test.

## Development

By Peter Mutua Malonza. This was an AI-assisted project, built with Claude. Run the tests with
`python3 -m unittest`.

MIT licence.
