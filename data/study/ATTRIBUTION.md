# Chaplain study pack: sources and attribution

Built by `build_study.py` on December 21, 2026. All files in this folder are derived only from the
downloads listed below. Markup was removed and whitespace normalised; no definitions, entries, or
references were written or changed by Chaplain. Raw downloads are kept outside the pack in
`/workspace/chaplain-private/study-src/`. `build-meta.json` records the SHA-256 of each download.

Updated December 21, 2026: the STEPBible TBESH/TBESG lexicons were replaced with the public-domain
OpenScriptures Strong's dictionaries, so the whole pack can be redistributed without permission.

## 1. Hebrew lexicon: Strong's Hebrew Dictionary (OpenScriptures)

- Title: A Concise Dictionary of the Words in the Hebrew Bible, with their Renderings in the King James Version, by James Strong (1894). OSIS XML edition from the OpenScriptures `strongs` repository.
- Download URL: https://raw.githubusercontent.com/openscriptures/strongs/master/hebrew/StrongHebrewG.xml
- Project page: https://github.com/openscriptures/strongs
- Downloaded: December 21, 2026. SHA-256: 1f9659ea208f4c498843a0280dacb1448627c33ca77712642d8705793ab66061
- License: Public Domain. The XML header gives `<rights>Public Domain</rights>` for the Strong's Hebrew and Greek works.
- Why the XML and not the JSON: the repository's JSON/JS conversions (`hebrew/strongs-hebrew-dictionary.js`, `greek/strongs-greek-dictionary.js`) carry the notice "Copyright 2010, Open Scriptures. CC-BY-SA." The XML editions state Public Domain, so the XML is used.
- Output: `lexicon-hebrew.json`, 8,674 entries (H1-H8674).
- Stored fields: Strong's number (`id`), Hebrew word (`word`), transliteration (`translit`), pronunciation (`pron`), derivation, Strong's definition (`def`), and KJV rendering (`kjv`).
- Not stored: the `<list>` items in each entry, and the `gloss` attribute, which the header marks as TWOT numbers ("Copyright © 1980 by the Moody Bible Institute"). Leaving them out keeps the pack public domain.
- Changes: markup removed; cross-references inside notes written as "H2616 (חָסַד)"; whitespace normalised.

## 2. Greek lexicon: Strong's Greek Dictionary (OpenScriptures)

- Title: Dictionary of Greek Words taken from Strong's Exhaustive Concordance, by James Strong (1890). XML edition 1.4 (2007) prepared by Ulrik Petersen, in the OpenScriptures `strongs` repository.
- Download URL: https://raw.githubusercontent.com/openscriptures/strongs/master/greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml
- Project page: https://github.com/openscriptures/strongs
- Downloaded: December 21, 2026. SHA-256: df928f01b37632f8af9f16289ce58d10b958014cb5dbd1e1ea715a8d311a0625
- License: Public Domain. The XML prologue says "Public Domain -- Copy Freely".
- Output: `lexicon-greek.json`, 5,523 entries. The XML lists all numbers G1-G5624, including 101 numbers marked "Not Used", which are skipped.
- Stored fields: Strong's number, Greek word, transliteration, pronunciation, derivation, Strong's definition, KJV rendering, and any note printed after the entry (for example "Compare G2570.").
- Changes: markup removed; Strong's cross-references written as "G25" or "H85"; inline Greek kept; leading ":--" removed from KJV renderings; whitespace normalised.

## 3. Easton's Bible Dictionary (1897)

- Title: Easton's Bible Dictionary, M. G. Easton, third edition, 1897 (electronic edition: Christian Classics Ethereal Library, ThML).
- Download URL: https://ccel.org/ccel/easton/ebd2.xml
- Downloaded: December 21, 2026. SHA-256: 10e3f432e38ee8197c30a613576dc363af3f29fa4aa90ebd0782533df906e5f1
- License: Public Domain (the file's `DC.Rights` element says "Public Domain").
- Output: `easton.json`, 3,964 entries under 3,962 headwords (Kadesh and Salmon each have two separate entries).
- Changes: ThML markup removed, scripture-reference text kept as printed, non-breaking spaces turned into normal spaces, line wrapping joined into paragraphs.

## 4. Cross-references: OpenBible.info

- Title: OpenBible.info cross-references (cross_references.txt), drawn mostly from the Treasury of Scripture Knowledge (public domain), with votes from OpenBible.info readers.
- Download URL: https://a.openbible.info/data/cross-references.zip (linked from https://www.openbible.info/labs/cross-references/)
- Downloaded: December 21, 2026. SHA-256: eb555c29fd4e27c1c6bde5c8271a20147e834ba9dcdba93101ae8b36aca49192
- License: Creative Commons Attribution (CC BY). The file header reads "www.openbible.info CC-BY"; the download page says "all content is licensed under a Creative Commons Attribution License". Neither names a version number. CC BY allows redistribution with credit.
- Output: `xref.json`, indexed by source verse: 344,799 reference rows in the download; 341,506 kept; 3,293 rows with zero or negative votes (voted down by readers) dropped; 29,321 source verses indexed. Each list is sorted by votes, highest first.

## 5. Concordance and verse text

- The concordance searches the Bible text already stored for Chaplain: WEB Update (`data/webu/json`, public domain) and KJV (`data/kjv/json`, public domain). By default it searches the 66-book canon; `--book` can name a deuterocanonical book stored in WEB Update.

## Suggested credit line

Lexicons: Strong's Hebrew and Greek Dictionaries (James Strong, 1890/1894), public domain, XML editions via OpenScriptures (github.com/openscriptures/strongs). Dictionary: M. G. Easton, Easton's Bible Dictionary (1897), public domain, via CCEL. Cross-references: OpenBible.info, CC BY. Scripture: World English Bible Update and KJV, public domain.
