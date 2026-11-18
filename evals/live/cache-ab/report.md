# Retrieval cache A/B benchmark

- Generated at: `2026-11-18T00:02:37.615522+00:00`
- Git commit: `33cd251f767cbab32a9361d1031441ce0361ec42`
- Retrieval provider: `auto`
- Workload: 12 searches + up to 2 scrapes each, run twice on one cache dir

| Metric | Cold | Warm |
|---|---:|---:|
| Provider calls | 36 | 0 |
| Cache hits | 0 | 36 |
| Cache misses | 36 | 0 |
| Mean call latency | 3184.6ms | 0.1ms |
| p50 call latency | 865.9ms | 0.1ms |
| Search mean | 7915.4ms | 0.1ms |
| Scrape mean | 819.2ms | 0.1ms |

**Provider calls avoided: 100.0%** — **mean latency reduction: 100.0%**
