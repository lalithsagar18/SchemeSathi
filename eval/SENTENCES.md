# Sentence reading test

Made by `npm run eval:sentences` on 28 December 2026. It is overwritten each run.

**Verified: 0 of 60 sentences.** Only verified sentences count in the final numbers.

## Final numbers (verified sentences)

No sentence is verified yet, so there are no final numbers.

## Draft numbers (all sentences, verified or not)

For finding mistakes. Do not quote them. The patterns have been adjusted to these sentences'
earlier misses, so new sentences will be read less well than this.

| Field | English | Hindi | Telugu | All |
|---|--:|--:|--:|--:|
| occupation | 20/20 (100%) | 19/20 (95%) | 19/20 (95%) | 58/60 (97%) |
| age | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 60/60 (100%) |
| state | 20/20 (100%) | 18/20 (90%) | 20/20 (100%) | 58/60 (97%) |
| gender | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) | 60/60 (100%) |

Only the sentences that state the field:

| Field | English | Hindi | Telugu | All |
|---|--:|--:|--:|--:|
| occupation | 14/14 (100%) | 13/13 (100%) | 13/14 (93%) | 40/41 (98%) |
| age | 13/13 (100%) | 11/11 (100%) | 12/12 (100%) | 36/36 (100%) |
| state | 16/16 (100%) | 14/16 (88%) | 16/16 (100%) | 46/48 (96%) |
| gender | 10/10 (100%) | 15/15 (100%) | 8/8 (100%) | 33/33 (100%) |

## Mistakes

- s38 (Hindi) “कोटा में दूसरों के खेतों में मज़दूरी का काम है मेरा, उम्र 44 साल।”: state: expected RJ, got nothing
- s39 (Hindi) “पैंसठ का हो गया हूँ बेटा, अब खेती नहीं होती, सूरत में लड़के के पास रहता हूँ।”: occupation: expected nothing, got other; state: expected GJ, got nothing
- s59 (Telugu) “నేను వితంతువును, నాకు నలభై ఏళ్లు, సిరిసిల్లలో చేనేత పని చేస్తాను.”: occupation: expected artisan, got nothing
