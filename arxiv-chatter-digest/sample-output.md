# Sample output

Made by Desearch · https://desearch.ai

Run: 2026-12-26 05:48 to 05:50 Asia/Tbilisi, exit 0.

```bash
python arxivchatter.py "graph neural networks" --out out
```

```json
{
 "out": "out/20261226-054858-graph-neural-networks",
 "calls": 43,
 "candidates": 43,
 "resolving": 43,
 "in_window": 25,
 "chosen": 15,
 "zero_mention": 4,
 "x_search_failed": 0,
 "cost_reported_usd": 0.054,
 "x_cost_calculated_usd": 0
}
```

- 8 `search-api` calls (`include_domains: ["arxiv.org"]`), 10 links each, $0.003 each (cost from the tool result).
- 43 arXiv ids found, all 43 resolve in the arXiv API, 25 inside the 30-day window. 15 papers kept, and the CSV uses the arXiv title.
- 15 Extract reads of abs pages (`js: false`): 15 bodies on the first try, $0.0005 each (cost from the result metadata).
- 15 X searches, $0.0015 each (cost from the result metadata): 11 papers with at least one X post naming them, 4 with none. 4 searches got "at capacity" first (5 busy answers in all) and passed on a retry. Paper and post dates are in the CSV and digest.
- Cost: $0.054 reported for the whole run.

Files: `samples/papers.csv`, `samples/digest.md`.

## Top of the digest

# Arxiv Chatter Digest: graph neural networks

Papers Desearch returned and public X posts that named them. Paper window 2026-11-26 to 2026-12-26 (arXiv first-version date), X posts from each paper's date. Fetched 2026-12-26T05:48+04:00.

15 papers checked, 11 with at least one X post naming them.

## 1. From Heuristics to Graph Neural Networks: A Systematic Experimental Benchmark of Modularity-Based Graph Clustering

https://arxiv.org/abs/2612.18459 . 2026-12-11 . Adil Chhabra, Kenneth Langedal, Christian Schulz

**X posts naming it:** 3

> Community detection in complex networks is often framed as modularity maximization. Over two decades, research has split into two largely separate communities: classical combinatorial heuristics that use only graph structure, and deep graph neural networks (GNNs) that include node attributes through continuous modularity relaxations. Because each community mostly tests against methods from its...

- https://x.com/i/status/2132544193536881100 (2026-12-14, 0 likes, an X account): "From Heuristics to Graph Neural Networks: A Systematic Experimental Benchmark of Modularity-Based Graph Clustering https://t.co/hnelKNoQ7d"
- https://x.com/i/status/2132401276520665276 (2026-12-14, 29 likes, an X account): ""From Heuristics to Graph Neural Networks: A Systematic Experimental Benchmark of Modularity-Based Graph Clustering". Leiden and VieClus lea"
- https://x.com/i/status/2132405687179231510 (2026-12-14, 0 likes, an X account): "From Heuristics to Graph Neural Networks: A Systematic Experimental Benchmark of Modularity-Based Graph Clustering Adil Chhabra, Kenneth Lan"

## 2. NeoGFM: A Prior-Fitted Graph Foundation Model for Node and Link Tasks

https://arxiv.org/abs/2612.25112 . 2026-12-15 . Borun Shi, Alfred Clemedtson

**X posts naming it:** 2

> Graphs naturally represent a variety of real-world connected data. Many graph problems map to predictive tasks on nodes and edges. Classical algorithmic methods and supervised machine learning models such as graph neural networks have been used to solve such problems. However, they often underperform, are bottlenecked by expressiveness, or require significant end-user expertise. Recent advances...

- https://x.com/i/status/2133227332366159994 (2026-12-16, 0 likes, an X account): "NeoGFM: A Prior-Fitted Graph Foundation Model for Node and Link Tasks https://t.co/bFuhJrt4Q8"
- https://x.com/i/status/2134343567321838029 (2026-12-19, 0 likes, an X account): "https://t.co/yeZQneY0QR"

## 3. Spectral Re-Basin for Aligning Neural Weights

(continues in samples/digest.md)
