# Local score acquisition and provenance

Executed on 30 October 2026. Files live in XDG data, never in Git.

This is a dated acquisition/provenance record. The 2026-11-12 documentation review
checked the scripts and manifests, without downloading sources or rechecking the
ordinary library. Counts, reference qualities and missing assets below describe
that acquisition, not every current installation. The packaged Aeolian Learning
counterpart is separate; see [its review](aeolian_harp_etude_op25_no1_learning.md).

## Paderewski scans

Ten complete volumes downloaded through the normal public IMSLP → IMSLP EU flow, without authentication or restricted-download bypass: I Preludes, II Études, III Ballades, IV Impromptus, VI Sonatas, VII Nocturnes, VIII Polonaises, IX Waltzes, X Mazurkas and XVIII Minor Works. The exact URLs are recorded in `scripts/acquire_scores.py`; every cached PDF has a `.source.json` sidecar containing its URL, SHA-256, page count, download date and rights notice.

The [IMSLP collection listing](https://imslp.org/wiki/Chopin_-_Paderewski_Complete_Edition) identifies these urtext editions with its public-domain/edition notes. This app caches the requested files for the user's local library and does not redistribute them. No scans are committed or packaged in the application source.

`python scripts/index_downloaded_scores.py` fills 41 unset per-work ranges for the exact hashed downloads. The printed tables of contents and actual PDF page offsets were visually inspected; Étude bookmarks were also used. The script never overwrites existing user bounds or applies its indices to a replaced scan. First-measure page links are supplied; comprehensive measure-to-page maps still require review before automatic turning can be useful across an entire piece.

The cached Waltzes volume contains B.46 but does not contain B.150 or Sostenuto B.133; those works point to a supplementary score slot instead of falsely displaying another work as their score.

## Schott Raindrop Prelude

On 24 November 2026 the supplied [IMSLP #930923 scan](https://imslp.eu/files/imglnks/euimg/0/0b/IMSLP930923-PMLP2344-CHOPIN-Pelude_No._15.pdf) was installed in the local Linux Practice library with the reviewed page map below. The edition is Schott, Mainz, 1952, edited by Emil von Sauer, ED 09200. [IMSLP lists it as public domain with a Non-PD US notice](https://imslp.org/wiki/Preludes,_Op.28_(Chopin,_Fr%C3%A9d%C3%A9ric)). The app stores the exact PDF locally without bundling it.

PDF pages are one-based. Pages 1–3 are the title, blank page and dedication. The first music leaf is unnumbered in the scan, followed by printed pages 5–7.

| PDF page | Measures | Bars counted per system |
| --- | --- | --- |
| 4 | 1–23 | 4, 5, 5, 5, 4 |
| 5 | 24–47 | 4, 5, 5, 5, 5 |
| 6 | 48–67 | 5, 5, 5, 5 |
| 7 | 68–89 | 5, 5, 5, 7 |

Each boundary was matched to the corresponding ordinal and musical opening in the imported NIFC Breitkopf & Härtel first-edition reference (028-1-BH-015). The lower-staff tie from measure 47 into 48 is one example where a sounding note carries across the page break. This review covers page boundaries and measure numbering. The first-edition reference remains provisional and following it requires **Follow provisional references** along with live recognition and automatic page turns.

On another Linux installation with the matching first-edition reference already imported, download the supplied PDF and run the following from the repository root.

```sh
.venv/bin/python scripts/install_raindrop_score.py /path/to/downloaded.pdf
```

The installer checks the PDF, source MusicXML and stored-note fingerprints before assigning the four-page range and writing its map. It preserves existing custom assignments and calibration. Reload the browser view after installation to refresh Library metadata.

## Symbolic references

Score-derived data retains its source terms and attribution, including the
notices embedded in the packaged Learning references, reference annotations
and review data. The [project’s MIT License](../LICENSE) covers the original
software and documentation.

40 of the repertoire works were downloaded from [The Fryderyk Chopin Institute's first-edition encodings](https://github.com/pl-wnifc/humdrum-chopin-first-editions), pinned to commit `95dfb105c1669c72d10b04088566154f12d3dc1c`. Source licence: CC BY 4.0. Full attribution:

First Editions of Fryderyk Chopin's Music; Copyright 2017–2021 The Fryderyk Chopin Institute (https://nifc.pl); https://chopinscores.org; https://github.com/pl-wnifc/humdrum-chopin-first-editions; https://creativecommons.org/licenses/by/4.0.

The downloaded Humdrum encodings were converted with Music21 into MusicXML and parsed with Partitura. Their original encodings and attribution are cached alongside the XML. Selection uses the repository's documented opus/publisher/work naming convention. These conversions are **Unreviewed digital scores**; their measures, repeats, ties, accidentals, voices and ornaments have not all been checked against the printed Paderewski pages. Source MusicXML is immutable; the reference review editor changes a versioned analysis representation, explicitly separate from source rendering.

Two additional unreviewed CC0 MusicXML references were downloaded from the score publisher Noctave: [C-sharp-minor Nocturne B.49](https://noctavepiano.com/partitions/chopin-nocturne-b49/) and [A-minor Waltz B.150](https://noctavepiano.com/partitions/chopin-valse-b150/). Their pages state the CC0 terms and underlying edition/transcription sources. They are not asserted to be Paderewski transcriptions.

Thus **42 of 44 repertoire works had unreviewed MusicXML references in this acquisition**. No legitimate suitable MusicXML for B.46 and Sostenuto B.133 was imported in this pass. Missing references are explicitly shown in the library. The implemented app accepts user-supplied XML/MXL and labelled MIDI references for recognition; labelled MIDI does not invent score measures.

## Later scan-reviewed Practice counterparts

The user-narrowed nine-piece Paderewski audit is complete and tracked separately in [the counterpart audit](LIBRARY_COUNTERPART_AUDIT.md) and `data/library_counterpart_audit.json`. The other 31 original candidates are deferred by the user. These **Reviewed digital scores** are separate measured MusicXML references; none of the 42 acquired source references is silently relabelled or overwritten. Reviews state the exact scan fingerprint, every checked measure/staff, corrections and excluded notation. Three Learning pitch/attack studies and three source-derived Nocturne exports do not establish that the measured Practice references are reviewed.

## Running acquisition on another installation

The explicit [Nocturne Practice counterpart builder](RECOGNITION.md#three-complete-source-derived-nocturne-counterparts)
also exports complete native MEI/SVG/MIDI and attack inventories for the cached
Op. 9 Nos. 1–2 and Op. 72 No. 1 sources. It pins both native-source and prior
MusicXML fingerprints, preserves ties and source problem markers, and makes no
library/database writes. These are unreviewed first-edition exports; no
full Paderewski pitch audit or new Learning lesson is implied.

The [Nocturne score revision builder](NOCTURNE_EDITION_PILOT.md#full-score-revisions)
exports separate unreviewed MusicXML for those three works. It records the
specific printed measures corrected from the pinned Paderewski scan and
preserves the first-edition attribution.

The same native sources now also supply a packaged, fingerprinted written-dynamics
supplement for these three Nocturnes. The older MusicXML conversions omitted those
directions. Audio ranking can combine the recovered markings with existing
matched velocities without rewriting source scores or promoting reference
quality. See [musical-evidence ranking](AUDIO_QUALITY_RANKING.md).

```sh
.venv/bin/python -m pip install -e '.[acquisition]'
.venv/bin/python scripts/acquire_scores.py
.venv/bin/python scripts/acquire_references.py
.venv/bin/python scripts/index_downloaded_scores.py
```

The first two scripts are explicit network operations, never run during ordinary startup or recording. Re-running does not replace already imported score/reference files. Failed or unavailable sources are reported; restrictions are never bypassed.

The reference acquisition script resolves NIFC's current `main` commit at run
time and records the resolved commit in source URLs. It is not pinned to the
historical commit above, so this sequence does not promise byte-identical
reproduction. Reviewed Learning/pilot builders and page-link application instead
require their recorded source fingerprints. To review/apply the later page-map
manifest, follow [Reviewed page links](REVIEWED_PAGE_LINKS.md); basic indexing
alone installs opening links.

Library supports additional named editions, provenance, PDF volumes and single-work sources. The local OMR inventory resolves the actual file and edition for each mapped work. [Catalogue audit](DIGITAL_SCORE_AUDIT.md)
