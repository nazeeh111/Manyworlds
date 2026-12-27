# Manyworlds release files

[Project](https://github.com/nazeeh111/Manyworlds/tree/main) · [Live replay](https://nazeeh111.github.io/Manyworlds/) · [Version 1 files](v1.0.0/)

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
