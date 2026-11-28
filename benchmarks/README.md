# Retrieval measurement protocol

Run `python -m benchmarks.retrieval` from the product checkout. The harness constructs disposable Git repositories, commits generated English topic Markdown and exercises the same search dispatch as CLI and MCP. Workload sizes are 100, 1,000 and 10,000 approved entries. The gold labels for a toy prototype query, estimation query, and absent query are fixed before measurement. Include unrelated noise and wrong-scope decoys with the exact search terms. Test revocation, freshness and scope separately in the regression suite.

Measure index rebuild, first query with no index (cold application cache; OS cache is uncontrolled), repeated warm queries and a changed topic update, using monotonic wall time. Compare query-time reads of **all authorized active Markdown** with ranked results, separately recording end-to-end full read time, payload size, and recall. The scan is a reference baseline and does not pass private or out-of-scope data to a host. No model call, paid service or customer data. Use exact cl100k_base counts when tiktoken and its vocabulary are available; otherwise report bytes and leave token fields null. CPU, OS, Python and Git versions accompany the results.

Predeclared engineering gates for this benchmark on one development machine:

- No out-of-scope/inactive results and no results for an absent query; these are correctness requirements at every size.
- All hand-labelled toy items returned within the first five. The labels measure literal/context matching on this fixture; semantic recall on real projects requires a different evaluation.
- Warm p95 under 250 ms at 10,000 entries for interactive use. A single changed topic must require exactly one blob reparse. Rebuild and cold time recorded separately.
- At least 90% payload-byte reduction vs returning the authorized corpus at every size, while meeting the recall gate. Token counts, wall time and dispersion are reported independently.

No runtime dependency on a model tokenizer. A benchmark of API retrieval does not measure host reasoning, human correction counts or model billing.

To reproduce the tokenizer-enabled run in an isolated development environment, use `uv run --isolated --no-project --with tiktoken==0.12.0 python -m benchmarks.retrieval --tokens`. This optional command downloads the tokenizer and vocabulary on first use. Runtime search has no network dependency. [Measured results](results.json) include all sizes, rounds, labels, token counts, latency percentiles and threshold outcomes. Counts describe the serialized result and the authorized reference corpus only.
