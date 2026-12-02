# Digital Score Studio

Open **Score Review** from the Library views. Under **Digital copies**, search by piece, composer or edition, then choose **Review against Library scan** for any installed MusicXML copy. The list includes reviewed, unreviewed and older copies. Import a PDF and set the piece's edition and page range in Score Library if the copy needs a scan. The editor displays the edition of the copy and the edition of the scan, with independent page controls for multi-page comparisons. Files with their own page breaks have a **Digital page** selector. Otherwise, scroll the engraving to reach later measures.

The review saves corrections against a snapshot of the installed MusicXML and mapped PDF. Use **Saved reviews** to reopen a previous comparison after changing the scan or its page range. The original MusicXML and PDF remain intact. **Export corrected MusicXML** downloads the selected revision. To use it in Practice, complete the visual checks and choose **Approve for Practice**. Older MusicXML files with pre-existing validation errors can be repaired in stages. Approval requires the full score to pass validation.

Under **OMR jobs**, the list refreshes while open and shows job status, edition, PDF pages, discrepancies and engine errors. Choose **Review digital score** to load a candidate, or open a listed piece's studio to manage processing. **View OMR jobs** under **Batch digitization** opens the same list. Score Library filters apply to the works you queue. The list covers every piece in the configured OMR workspace.

**Show more filters** in Score Library reveals composer, repertoire, genre and score-tag options. Collapsing the controls keeps your selections, and **Clear all** resets them.

Choose **Digitize score** on a Library card, select the imported edition and inclusive PDF pages, then choose **Generate digital score**. A normalized crop applies to every selected page. Use the rotation, resolution, deskew, border trimming and noise controls to retry with different inputs. Batch digitization queues the currently filtered, mapped works. The engine jobs run sequentially with a one-core CPU quota, a 3 GiB memory limit and a 256-task limit. Each export has an independent timeout. Files and model weights stay local.

**Review digital score** opens a candidate built from the Audiveris reading. Compare its entire engraved page with the original PDF and use the discrepancy queue to inspect homr's alternative. Matching readings still require review. Use the independent zoom controls and pan either panel. The page controls follow the candidate's PDF page breaks when they cover the selected range. When some breaks are missing, the saved Audiveris project can supply suggested boundaries if its sheet order and measure numbers agree with the export. If the boundary cannot be established, the digital score follows its own exported page breaks, or scrolls continuously when there are none. Turn off **Link source and digital pages** to compare different pages or record a measure on a different PDF page. Selecting a measure follows its recorded page when available and the controls are linked. Exact PDF note positions require separate evidence.

Tap any rendered notehead on the page to open its measure and select the event, or use the measure editor directly. The controls edit pitch, spelling, chord membership, attack position, voice, staff, duration, grace notes, ties and common ornament marks. The measure MusicXML editor supports additional notation and adjacent measure splits or merges. Each saved revision keeps its MusicXML, parent, fingerprint and reason. Undo and redo operate on saved revisions. The local MusicXML 4.0 schema checks structural validity.

Record a decision for each discrepancy and check every musical dimension against its printed page. Explicit Practice approval checks the revision, coverage, edition and source fingerprint. It imports a distinct reference through the regular Practice pipeline and makes it preferred for the same piece and edition. Unambiguous reviewed page starts feed score following. Previous references and MIDI read-throughs remain available. To approve a different edition or page range, first link that edition and range to the work.

Choose **Create or revise Learning lesson** after Practice approval. Review the proposed teaching sections, order, chunks and focus before accepting the plan. Learning uses its usual per-hand visible study, hidden recall and connection stages. The authoring converter supports single-part piano notation with consecutive measure numbers. Confirm each written grace attack and choose any permitted extra pitches around a printed ornament. Repeat traversal, transposition and grace notes without a following attack on the same staff require separate handling. The packaged lessons remain available.

For a supported same-edition revision, inspect the measure changes for each staff. The migration preview maps note occurrences by measure, staff, attack and pitch. Choose whether to retain, retire or remap each personal rule before accepting. Affected automatic passes require reassessment. Compatible passes, manual learnt marks and attempts carry over or remain in history with their original evidence. Related Learning rules are accessible from the review workspace.

## Resuming the isolated catalogue audit

Run the following from the checkout with the engine paths configured. Choose a separate private workspace outside the application data directory. Omitting `--run` inventories and reports. Use `--piece ID` to process or retry a specific work or `--retry-failed` to retry failed jobs in bulk. The snapshot copies source scores and available baseline MusicXMLs. Completed engine attempts survive a retry.

```bash
scripts/test-capped .venv/bin/python scripts/digital_score_audit.py \
  --source ~/.local/share/chopin-studio \
  --workspace ~/.local/share/chopin-studio-audits/digital-studio --run
```

The workspace contains `manifest.json`, `audit.md` and jobs indexed by source identity and settings. Each successful engine retains its raw export and sanitized MusicXML. A finished job contains a candidate, engine discrepancy queue and any available Practice and Learning baselines. Choose a separate workspace for resolution experiments with `--pixels`. Aligned-measure and attack counts quantify agreement and inspection workload. Unmatched spans remain visible and accuracy over the entire printed edition requires visual verification.

Set `CHOPIN_SCORE_STUDIO_DIR` to the absolute workspace `jobs` directory before launching a Linux Library instance that has the matching work IDs and source editions. Use a single application instance per job workspace when reviewing or rerunning the audit. Ordinary startup performs no model acquisition or OMR. [Local engine setup](OMR_ENGINE_SETUP.md)
