# Monitoring

The protected `GET /metrics` endpoint exposes aggregate, in-memory operational counters. It does not include submitted article text, extracted claims, fact-check query text, API keys, or per-request identifiers.

The response contains:

- total analyses, reliable fake/real classifications, abstentions, and average confidence;
- opt-in `/analyze` fact-check request count and the number of cards returned;
- counts for `no_matches`, `no_relevant_matches`, `timeout`, grouped `http_*`, `error`, `no_api_key`, `parse_error`, `no_claims`, `results`, and `other` outcomes;
- median and p95 latency over the most recent 200 completed `/analyze` requests.

Counters and the bounded latency history reset when the server restarts. This is especially important on Render's free tier, where sleeping or restarting the service removes the in-memory history.

## Reading the endpoint

When `METRICS_ACCESS_TOKEN` is configured, send it as a bearer token:

```powershell
$headers = @{ Authorization = "Bearer $env:METRICS_ACCESS_TOKEN" }
Invoke-RestMethod http://localhost:8000/metrics -Headers $headers
```

The frontend displays the monitoring card only when it can access this protected endpoint. It never embeds the metrics token in browser code. If the endpoint is not configured or is unauthorized, the main analysis UI continues to work and the card remains unavailable.

The dashboard card only appears when the page can reach a metrics endpoint; in the public deployment it normally cannot. Operators should read `/metrics` directly with the bearer token.

## Signals worth watching

- A growing timeout share can indicate Google Fact Check API latency, network problems, or an overly tight request budget.
- A high abstention rate means many submitted texts are below the conservative style-score threshold; this is expected for short claims and should not be counted as fake or real.
- A rising p95 while the median stays stable suggests occasional slow requests and is more actionable than the average alone.
- Fact-check card counts are lookup outcomes, not truth or accuracy measurements.
- `results` counts lookups that returned at least one card; `other` counts only unrecognized reason codes.

The counters are intentionally low-cardinality and contain no user content. They are not a replacement for durable, privacy-reviewed observability.
