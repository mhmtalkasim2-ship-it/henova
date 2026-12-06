# Bitcoin Solo Mining — Android Source Audit

Status: source review only. No APK has been built, no mining session has started, and no production HENOVA or Supabase resources have been changed.

## Agreed operating behavior
- Mining starts only after the admin explicitly presses Start.
- Mining continues in an Android foreground service while the user switches apps or locks the screen.
- A persistent Android notification exposes the active session and a Stop action.
- Stop must cancel watchdog/alarm work, clear the persisted mining-request flag, stop hashing, and close the Stratum socket.
- A reboot must never silently restart mining. A new explicit Start action is required.
- Thermal/battery safety limits must stop or throttle work.
- First pool testing is Signet only; do not configure a mainnet payout address for the initial test.
- HENOVA is a monitor/control surface only. Mining hashes run on Android, not in Supabase Edge Functions.
- No writes to HENOVA balances, withdrawals, promo codes, tasks, or user records.

## Reviewed upstream candidate
Repository: https://github.com/VirtusVerbis/BTC_Anrdoid_Miner

Reviewed source includes the Android manifest, foreground mining service, Stratum client, native mining engine, TLS pinning code, encrypted configuration storage, native CMake configuration, and fake Stratum test server.

## Findings requiring changes or verification before APK distribution
1. The manifest declares a foreground mining service and a non-exported alarm receiver. The service uses sticky service behavior, a persisted mining-request flag, and an alarm watchdog to resume an interrupted session. This is compatible with continuing an explicitly started session in the background, but Stop must reliably cancel all resume paths. Reboot behavior must be tested and must not auto-start.
2. The foreground service supports partial wake locks and alarm wakeups. Defaults must be conservative and the app must expose a clear Stop control in the notification.
3. The native CMake configuration currently requires glslangValidator or glslc to compile GPU shaders. A CPU-only build path is needed for predictable CI and broad device compatibility.
4. TLS certificate pinning is optional per configured pool. A pool without a saved pin falls back to the platform trust store and displays a warning. Signet endpoint identity and TLS behavior must be independently verified before use.
5. The upstream repository has no published GitHub Releases at the time of this review. Do not install third-party APKs or treat a build as trusted solely because it compiles.
6. The included fake Stratum server deliberately returns random accepted/rejected responses unless configured otherwise. Its accepted responses are not proof of valid shares or a found Bitcoin block. It is only a protocol/UI test fixture.
7. Native hashing code and Vulkan buffer handling still require focused review and automated tests. The upstream native SECURITY.md itself recommends a dedicated native security review.

## Required validation sequence
1. Build from pinned source in CI; record source commit and artifact checksum.
2. Run native SHA-256 self-tests and unit tests.
3. Run local fake-Stratum protocol tests, clearly labelled as simulation only.
4. Connect to a verified Bitcoin Signet pool and confirm actual Stratum authorization and accepted/rejected share handling.
5. Test Start → background/lock → notification Stop, plus process-kill and reboot cases.
6. Confirm no mining resumes after Stop or reboot without a new explicit user action.
7. Only after these checks, consider connecting the dashboard in the separate HENOVA development branch.

## Important limitation
A phone CPU has negligible Bitcoin mainnet mining power compared with dedicated ASIC miners. This is an educational/lottery-style experiment, not a realistic income method. The Signet test has no monetary value.

## Development-branch implementation progress

- Added `tools/prepare_bitcoin_miner.py`, a guarded patch script that adds a Stop action to both the minimal and active persistent Android mining notifications. It refuses to patch if the upstream source markers differ from the reviewed revision.
- Added `.github/workflows/build-solo-miner-apk.yml` to build the pinned upstream source in an isolated GitHub Actions job, run unit tests, create a debug APK, and publish a short-lived APK artifact with SHA-256 checksum.
- Upstream source is pinned to commit `9869b70f7d526d59ceaf9cf35d7695698bd7b111`; the build is not tracking an unpinned moving branch.
- The workflow is present only on `feature/admin-bitcoin-solo-mining`. No workflow run is visible for the latest workflow commit yet, so no APK artifact or checksum has been produced.
- No code from this experiment has been merged into HENOVA's default branch. No Supabase configuration or production game data has been touched.
