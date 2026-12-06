SHA256Coin Core 3.1.0 Release Notes
===================================

SHA256Coin Core 3.1.0 is a **maintenance release and not a mandatory upgrade**. It makes no change to the consensus rules, the P2P protocol or the RPC interface: nodes on 3.0.2 and 3.1.0 follow the same chain and talk to each other as before. What changed is the naming inside the software and its supporting files, the application icons, and some translations.

3.1.0 is based on Bitcoin Core 31.1, like 3.0.0 to 3.0.2. These notes list what changed since SHA256Coin Core 3.0.2. If you are upgrading from an older version, the [3.0.2 release notes](release-notes/release-notes-sha256coin-3.0.2.md) apply too.

What to do
----------

- **Node operators:** upgrade at your convenience. No reindex is needed, and data directories, wallets and configuration files carry over unchanged. The `sha256coind`, `sha256coin-cli`, `sha256coin-qt`, `sha256coin-tx`, `sha256coin-util` and `sha256coin-wallet` file names are the same as in 3.0.2.
- **Operators who use the init scripts, service files or shell completions from `contrib/`:** the files were renamed to match (see "Packaging and operators"). If you copied them to your system, check that the names and paths you use still exist.
- **Merge-mining pools and everyone else:** nothing to do.

No changes to consensus, P2P or RPC
-----------------------------------

- No change to block or transaction validity, chain parameters, checkpoints or the peer protocol version (70101).
- No RPC method, parameter or result changed. The built-in `help` text now uses SHA256Coin names in its examples, and the user agent your node announces carries the new version number.

Internal renaming
-----------------

The software inherited many Bitcoin names from the upstream code. These were renamed to SHA256Coin names:

- **Build targets and test programs**, for people who build from source: `test_sha256coin`, `bench_sha256coin`, `test_sha256coin-qt`, the `sha256coin-node` and `sha256coin-gui` programs of the multiprocess build, the CI jobs and the man pages. The programs you run (`sha256coind` and the others listed above) keep their names.
- **The `sha256coin -m` wrapper now works.** `sha256coin -m node`, `-m gui` and the other sub-commands look for the SHA256Coin program names, as intended. The wrapper is a source-build tool: it is **not included in the release archives**, and is installed by `cmake --install` when you build the software yourself.
- **Resource and installer names**, the RPC examples in `help`, and the program names printed in some messages and in the documentation.
- A few internal names that users never see were deliberately left unchanged. The `DisplayBitcoinUnit` settings key was kept so that existing settings keep working. The library and source file names were kept to make future merges with upstream Bitcoin Core easier.

Icons
-----

- New application icons built from the SHA256Coin artwork. Small sizes show a simplified version (a single "S" at 16 and 20 pixels, "S256" at 32 and 48 pixels) so that taskbars and window lists stay readable. The window and tray icon of the GUI use the same per-size images.
- Testnet and signet use their own, calmer colours (green and olive yellow).

Translations
------------

- 43 GUI texts that were renamed in the program still carried the old "Bitcoin" wording in the translation files, so they showed untranslated in every language. They are re-attached, so the existing translations are used again. A few inflected forms in some languages (for example Czech, Finnish, Polish) and still contain the old name.

Packaging and operators
-----------------------

- `contrib/init/`: `sha256coind.service`, `sha256coind.init`, `sha256coind.conf`, `sha256coind.openrc`, `sha256coind.openrcconf` and `org.sha256coin.sha256coind.plist` replace the `bitcoind.*` and `org.bitcoin.bitcoind.plist` files. They use the `sha256coin` user and group, `/etc/sha256coin/sha256coin.conf` and the `SHA256COIND_*` variables.
- `contrib/completions/`: the Bash and Fish completions are named `sha256coin*` and `sha256coind*`.
- `share/examples/sha256coin.conf` replaces `bitcoin.conf`, and the man pages in `doc/man/` are named after the programs.
- The documentation now gives the real data directory (`~/.sha256coin`, `%LOCALAPPDATA%\SHA256Coin`, `~/Library/Application Support/SHA256Coin`) and the `sha256coin.conf` file name.
- The Linux desktop autostart entry now has a description.
- The build documentation now points to the s256-core repository (`https://github.com/sha256coin/s256-core.git`) instead of the Bitcoin Core one.

Platforms
---------

No platform changes since 3.0.2. For reference, from the 3.0.1 notes:

- **macOS on Apple Silicon needs macOS 15 or later** (3.0.0 needed 14). The Intel macOS build already needed macOS 15.

Credits
-------

Thanks to everyone who contributed to this release: the SHA256Coin developers. SHA256Coin Core is based on Bitcoin Core, and we thank the Bitcoin Core developers for their work.

Earlier release notes
---------------------

Release notes for 3.0.2 are in `doc/release-notes/release-notes-sha256coin-3.0.2.md`, for 3.0.1 in `doc/release-notes/release-notes-sha256coin-3.0.1.md`, for 3.0.0 in `doc/release-notes/release-notes-sha256coin-3.0.0.md`, and for Bitcoin Core 31.1 in `doc/release-notes/release-notes-31.1.md`.
