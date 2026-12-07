# arabic-name-match

**Is `محمد بن عبدالله القحطاني` the same person as `MOHAMAD ABDULLA ALQAHTANI`? Yes. Is `Mohammed Saad Al-Ghamdi` the same person as `Mahmoud Saad Al-Ghamdi`? No. Most matching tools get both of these wrong.**

[![tests](https://github.com/usmanbilytica/arabic-name-match/actions/workflows/tests.yml/badge.svg)](https://github.com/usmanbilytica/arabic-name-match/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

In Saudi Arabia and the Gulf, the same person shows up under many spellings. One system holds the Arabic name from the national ID. Another holds a passport transliteration typed by a clerk. A third drops the father's name, adds `bin`, or writes `Al-` three different ways. Banks need to match these for KYC and sanctions screening, hospitals for patient records, and government for every data-sharing project.

The usual answer is fuzzy string matching. It fails both ways:

- **It can't compare scripts.** `محمد` and `Mohammed` share no characters.
- **It thinks look-alike names are the same person.** `Saad` and `Saud`, `Hassan` and `Hussain`, `Mohammed` and `Mahmoud` are one or two letters apart and are different people. Sort the tokens and it even rates *Mohammed Abdullah Al-Qahtani* and *Abdullah Mohammed Al-Qahtani* (a man and, in the usual naming chain, his son) as **identical**.

`arabic-name-match` understands how Arabic names are built.

![Accuracy of fuzzy matching and arabic-name-match on 119 labelled name pairs](assets/results.png)

## Quick start

```bash
pip install git+https://github.com/usmanbilytica/arabic-name-match
arabic-name-match compare "محمد بن عبدالله القحطاني" "MOHAMAD ABDULLA ALQAHTANI"
```

```text
SAME PERSON (likely)  score 1.00
  parts A: محمد · عبدالله · قحطاني
  parts B: mohamad · abdulla · qahtani
              محمد ↔ mohamad          1.00 (lexicon)
           عبدالله ↔ abdulla          1.00 (lexicon)
            قحطاني ↔ qahtani          1.00 (lexicon)
```

```text
$ arabic-name-match compare "Mohammed Saad Al-Ghamdi" "Mahmoud Saad Al-Ghamdi"
DIFFERENT  score 0.26
  parts A: mohammed · saad · ghamdi
  parts B: mahmoud · saad · ghamdi
              saad ↔ saad             1.00 (same)
            ghamdi ↔ ghamdi           1.00 (same)
  note: first names differ
  note: conflicting names: mohammed / mahmoud
```

Every score comes with the reasons, so a data steward can see *why* two records were linked.

```python
from arabic_name_match import compare, is_match

is_match("Abdel Rahman Khaled", "عبد الرحمن خالد")   # True
is_match("Saad Ali", "Saud Ali")                     # False

m = compare("Fahad bin Saad Al-Dosari", "Fahd Aldossary")
m.score, m.pairs, m.reasons
```

To score two name columns of a file row by row (for example, bank customers against a hospital register after a first join on date of birth):

```bash
arabic-name-match pairs linked.csv --a name_ar --b name_en > scored.csv
```

## How it works

1. **Normalise Arabic.** Remove diacritics and tatweel, fold `أ إ آ` to `ا`, `ة` to `ه`, `ى` to `ي`, and hamza seats, so `مُحَمَّد`, `مـحـمـد` and `محمد` are equal.
2. **Read the name's structure.** Drop `bin / ibn / bint / بن / بنت`, join compounds (`Abd Al Rahman`, `عبد الرحمن`, `Abu Bakr`), and strip the article in `Al-Qahtani`, `Al Qahtani`, `ALQAHTANI`, `القحطاني` and `آل سعود`.
3. **Look up known names.** A lexicon of 155 common given names and 45 Gulf family names lists the English spellings each is really written as (`Mohammed, Muhammad, Mohamed, Mohamad, Mohd...`). Two known names either are the same name or are not, so `Mohammed` never matches `Mahmoud` however close the letters are.
4. **Fall back to a phonetic skeleton.** Unknown names are reduced to a consonant skeleton shared by both scripts (`محمد` and `Mohammed` both give `mhmd`), with Gulf sound classes (`ق/ك/q/k/g`, `ث/ت/ط`, `ظ/ذ/ض/dh`). Spelling similarity can confirm a skeleton match but never overrides a different consonant, so `Hatem` and `Hazem` stay apart.
5. **Align the parts in order.** The first part (the person's own name) must agree. Middle parts can be missing (`Mohammed Al-Qahtani` vs `محمد عبدالله سعد القحطاني`), but two different known names in the same slot (`عبدالله` vs `عبدالرحمن`) count as evidence of a different person, not an omission.

## Benchmark

[`benchmark/pairs.csv`](benchmark/pairs.csv) has 119 hand-labelled pairs in six groups: Arabic vs English, English spelling variants, name structure (`bin`, `Al-`, `Abdul`, omitted middle names), Arabic spelling variants, look-alike names of different people, and names that are **not** in the lexicon.

```bash
python benchmark/evaluate.py --errors
```

| Method | Accuracy (all 119) | Accuracy (65 English-only) | False matches (all) |
|---|---|---|---|
| Fuzzy string match (difflib, token-sorted) | 68.9% | 50.8% | 37 |
| Transliterate Arabic, then fuzzy match | 68.9% | 50.8% | 37 |
| **arabic-name-match** (default threshold 0.82) | **99.2%** | **98.5%** | **1** |

The baselines are given their most accurate threshold on this very data, which they would not have in production. Even so, the best they can do is accept every pair: the look-alike negatives score *higher* than the true matches (median 0.88 vs 0.82 on English-only pairs).

**Read these numbers with care.** The set is small, it was written by the author, and one rule (spelling similarity must not override a consonant difference) was added after looking at its errors. It deliberately over-represents hard cases. The one remaining error is a real limitation: `Ammar` and `Amer` have the same skeleton and `Ammar` is not in the lexicon yet. The best way to make this benchmark trustworthy is pairs from other people; see below.

## Limits

- It matches **names**, not people. Two different men can both be `Mohammed Abdullah Al-Qahtani`. Use it together with date of birth, ID or phone before you merge records.
- The lexicon covers common Saudi and Gulf names. Levantine, Egyptian, Maghrebi and South Asian spellings are only partly covered and fall back to the skeleton.
- Order is assumed to be given name first. Family-name-first exports (`AL-OTAIBI NASSER`) should be reordered before matching.
- No machine learning. That's deliberate: every decision can be explained to an auditor. A learned model trained on real labelled pairs would likely do better on the long tail, and this benchmark is a place to measure one.

## Contributing

The most valuable contributions are small:

- **Name pairs for the benchmark.** Real-looking pairs (not real people's records) that you know are the same person or different people, especially ones this tool gets wrong. Add rows to `benchmark/pairs.csv`.
- **Lexicon entries.** A given or family name with the English spellings you have actually seen in records. Add them to `arabic_name_match/lexicon.py`.
- **Dialect and regional spellings** from outside Saudi Arabia.

Open an issue first if you want to change how matching works.

## Related

Part of a small set of open tools for data work in Saudi Arabia and the GCC:

- [gulf-pii-scanner](https://github.com/usmanbilytica/gulf-pii-scanner): find Saudi and UAE personal data in your tables
- [zatca-qr-lint](https://github.com/usmanbilytica/zatca-qr-lint): check ZATCA e-invoice QR codes for the mistakes that make them fail
- [gulf-date-dim](https://github.com/usmanbilytica/gulf-date-dim): Gulf date dimension with Hijri dates, weekend history and Saudi holidays
- [Gulf Text-to-SQL Bench](https://github.com/usmanbilytica/arabic-text-to-sql-bench): does your LLM understand the same question in English, MSA and Gulf dialect?

## License

MIT
