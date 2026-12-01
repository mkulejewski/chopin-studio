# Local OMR engines on Linux

Install Audiveris 5.11.0 for your Linux distribution, or extract the official Debian package into a private directory with `dpkg-deb -x`. Check its release SHA-256 before extraction. Set `CHOPIN_AUDIVERIS` to the absolute executable path. The adapter calls `-version`, then runs batch export with sheet swapping. It keeps the original project and exported MusicXML. English text recognition requires installed Tesseract language data. The local pilot had no OCR language installed. [Audiveris releases](https://github.com/Audiveris/audiveris/releases/tag/5.11.0) · [Command line](https://audiveris.github.io/audiveris/_pages/guides/advanced/cli/)

If Audiveris fails with the Java comparator-contract error, the adapter retries once with OpenJDK's legacy object sort and records the setting. Both attempts remain available for inspection. This compatibility result still requires visual review. [OpenJDK 25 Arrays implementation](https://github.com/openjdk/jdk25u/blob/master/src/java.base/share/classes/java/util/Arrays.java)

Install homr 0.7.1 in an independent Python 3.12 environment. The last command explicitly downloads the upstream segmentation, encoder and decoder weights. Set `CHOPIN_HOMR` to the environment's absolute `bin/homr` path. Jobs record each ONNX checksum. The adapter uses the CPU provider, one inference thread and no title OCR. The desktop workflow currently supports CPU execution.

```bash
uv venv --python python3.12 ~/omr/homr
uv pip install --python ~/omr/homr/bin/python 'homr[cpu]==0.7.1'
~/omr/homr/bin/homr --init --no-title --gpu no
```

The checkout also recognizes extracted engines in the ignored `output/digital-studio-tools` directory. PDF rendering uses Poppler's pdftoppm. The worker needs a Linux systemd user session, libseccomp and free space for page images, model outputs and immutable revisions.

Both engines use AGPL-3.0. The repository distributes adapters and the W3C MusicXML schemas. Distributors adding engine binaries must separately address license notices, corresponding source, modifications and applicable network-service obligations. homr publishes the weights under AGPL and documents distinct training-data terms and uncertainty concerning GrandStaff. Keep source score permissions with each edition. [homr upstream licensing FAQ](https://github.com/liebharc/homr/blob/main/LICENSE_FAQ.md) · [MusicXML schema provenance](https://github.com/w3c/musicxml/tree/v4.0/schema)
