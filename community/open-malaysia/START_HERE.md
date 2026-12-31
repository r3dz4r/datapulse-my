# First contribution: freshness detective
Requires Python 3.9+; no dependencies or API keys. From this directory run `python freshness.py sample.json`. Expected: stale, 48 hours. Change observed to null: expected unknown. Change observed to checked: expected fresh. This is synthetic practice, not evidence about Malaysia.

Next choose a public dataset and document its source, license, timestamp meaning and published cadence. Copy sample.json to a new local file and enter verified values. If cadence or timestamp is unknown, report unknown rather than inventing a threshold. Record the retrieval time and evidence. A stale timestamp alone does not establish an outage. Submit a draft finding for review, with reproduction steps and limitations. Never commit credentials or personal data.
