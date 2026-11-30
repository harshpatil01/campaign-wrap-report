# Sample data (synthetic)

Every file here is made up by `wrap/generate.py` with a fixed seed. Advertisers, IDs and numbers are fictional. Nothing comes from a real company or campaign.

Rebuild it with `python -m wrap generate`.

| File | Imitates | One row per |
| --- | --- | --- |
| `campaign_plan.csv` | booking / insertion order | line item |
| `id_mapping.csv` | trafficking sheet | line item |
| `ad_server.csv` | first-party ad server export | placement per day |
| `dsp.csv` | DSP export | DSP line per day |
| `verification.csv` | verification vendor export | placement per day |
| `planted_issues.csv` | answer key for the tests | planted problem |

## Planted problems

| Issue | What was done to the data |
| --- | --- |
| `large_gap` | the DSP counts 13 to 16% more than the ad server on one line |
| `review_gap` | the DSP counts 6.5 to 8.5% more on one line |
| `date_shift` | one campaign's DSP export is dated a day early (a simplified timezone problem) |
| `unmapped_id` | the trafficking sheet has two digits swapped in one DSP ID |
| `underdelivery` | one line ended at 80 to 86% of its booked volume |
| `high_ivt` | the verification vendor saw 5 to 7% invalid traffic on one line |

All other lines have normal gaps of 2 to 4%, delivery of 98 to 103%, and IVT under 1.5%.
