# Five-minute demo

This walkthrough demonstrates the separation between style classification and lookup of existing fact-checks. It assumes the app is running locally and that the optional fact-check API key is configured if live cards are desired.

## 0:00–1:15 — 5G sample

1. Open the dashboard and click **Load fake sample**.
2. Turn on **Check against existing fact-checks** and click **Analyze with Ensemble**.

Expected qualitatively: the page shows the normal style verdict and its caveat. If Google has matching indexed fact-checks, evidence cards appear above the classifier score with the matched claim, publisher, rating, date, and link. The cards are evidence of existing reviews, not proof produced by the classifier. With no key or no matching index entry, the page shows the corresponding explanatory empty state instead.

## 1:15–2:30 — Federal Reserve sample

1. Click **Load real sample**.
2. Keep fact-check lookup enabled and analyze it.

Expected qualitatively: unrelated fact-check cards should not be presented as a match. The model breakdown may disagree because the ensemble measures writing-style similarity to ISOT-style training data, not factual truth. The result keeps the style-similarity caveat.

## 2:30–3:30 — short RBI sentence

1. Replace the article text with: `The Reserve Bank of India kept the repo rate unchanged at its latest policy meeting.`
2. Leave fact-check lookup off and analyze it.

Expected qualitatively: the style layer shows the neutral abstention card rather than a FAKE/REAL verdict or confidence ring. Raw model scores remain available under the collapsed raw-scores section. Since lookup is off, no fact-check cards are requested.

## 3:30–4:30 — explanation panel

Return to either long sample and open **Why this style score? (Logistic Regression only)**. The panel shows only words from the submitted text, their direction, and relative contribution. It also states that these are dataset associations, not truth signals, and that the headline verdict combines all five models.

## 4:30–5:00 — monitoring and takeaway

If metrics access is configured, review the monitoring card or call `/metrics` with the bearer token. It shows aggregate fact-check outcomes, abstentions, and recent latency; the counters reset on restart. For the shortcut-learning context, see [`experiments/phase_e2/RESULTS.md`](../experiments/phase_e2/RESULTS.md). This demo intentionally provides no UI control for adding a fake dateline or otherwise manipulating source-style markers.
