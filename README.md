# Manyworlds release files

[Project](https://github.com/nazeeh111/Manyworlds/tree/main) · [Version 2 replay](https://nazeeh111.github.io/Manyworlds/) · [Version 1 files](v1.0.0/)

## Version 3.0.0

[Try the replay](https://nazeeh111.github.io/Manyworlds/v3.html) · [Python app](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v3.0.0/Manyworlds.pyz) · [Audit kit](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v3.0.0/Manyworlds-audit-v3.0.0.zip) · [Full source and data](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v3.0.0/Manyworlds-v3.0.0.zip) · [Research report](v3.0.0/Manyworlds-3.pdf) · [All files](v3.0.0/) · [Digests](v3.0.0/SHA256SUMS) · [Source revision](https://github.com/nazeeh111/Manyworlds/tree/bf273cdeca24a4becd47537fcb719fb46efb9f6c)

The standalone application embeds the trained model, the independent checkers and an example from the replication. The audit kit adds the two raw cases, alternative weights, scored deletions, loss certificates, Collector configuration and the user guide. The complete archive includes the three study cohorts and code to reproduce them.

~~~sh
git clone -b release-files --single-branch --depth 1 https://github.com/nazeeh111/Manyworlds.git downloads
cd downloads/v3.0.0
shasum -a 256 -c SHA256SUMS
python3 -BS Manyworlds.pyz demo
~~~

## Version 2.0.0

[Audit kit](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v2.0.0/Manyworlds-audit-v2.0.0.zip) · [Full archive](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v2.0.0/Manyworlds-v2.0.0.zip) · [All downloads](v2.0.0/) · [Digests](v2.0.0/SHA256SUMS) · [Exact source](https://github.com/nazeeh111/Manyworlds/tree/8168deecac6334889d7fd64996ca008f6f63913c)

The audit kit includes a trained model, a measured incident, both checkers, the CLI and OpenTelemetry rules. The full package adds the captures, training code, comparison records, independent proofs and offline replay. To verify all nine files, clone this branch and run the following.

~~~sh
git clone -b release-files --single-branch --depth 1 https://github.com/nazeeh111/Manyworlds.git downloads
cd downloads/v2.0.0
shasum -a 256 -c SHA256SUMS
~~~

## Version 1.0.0

The archive packages [the exact source tree](https://github.com/nazeeh111/Manyworlds/tree/fa8f827d6a0f8f8c5b02a2a2064cd12deb88dc87) used to generate these files. [Download Manyworlds 1.0.0](https://raw.githubusercontent.com/nazeeh111/Manyworlds/release-files/v1.0.0/Manyworlds-v1.0.0.zip) and check the [published digests](v1.0.0/SHA256SUMS).

To check every file at once, clone this branch and verify all eight entries.

```sh
git clone -b release-files --single-branch --depth 1 https://github.com/nazeeh111/Manyworlds.git downloads
cd downloads/v1.0.0
shasum -a 256 -c SHA256SUMS
```

The full archive contains the MIT license and notices for third-party materials. Source, weights, original captures and the auditor are available from [main](https://github.com/nazeeh111/Manyworlds/tree/main).
