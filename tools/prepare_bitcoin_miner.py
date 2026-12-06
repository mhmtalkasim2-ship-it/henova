#!/usr/bin/env python3
"""Apply the small, reviewable HENOVA test-build patch to the pinned upstream miner."""
from pathlib import Path

service = Path("app/src/main/kotlin/com/btcminer/android/mining/MiningForegroundService.kt")
source = service.read_text(encoding="utf-8")

marker = "    /** Builds a notification without touching [engine]. Use for first startForeground() to avoid timeout. */"
helper = """    /** Stop action shown on the persistent mining notification. */
    private fun createStopPendingIntent(): PendingIntent = PendingIntent.getService(
        this,
        404,
        Intent(this, MiningForegroundService::class.java).setAction(ACTION_STOP),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
    )

"""
if source.count(marker) != 1:
    raise SystemExit("Expected exactly one notification helper insertion point; refusing to patch.")
if "private fun createStopPendingIntent()" not in source:
    source = source.replace(marker, helper + marker, 1)

needle = "            .setOngoing(true)"
replacement = """            .addAction(
                R.drawable.ic_mining_notification,
                getString(R.string.mining_stop),
                createStopPendingIntent(),
            )
            .setOngoing(true)"""
if source.count(needle) != 2:
    raise SystemExit(f"Expected exactly two persistent notification builders, found {source.count(needle)}; refusing to patch.")
source = source.replace(needle, replacement)
service.write_text(source, encoding="utf-8")

manifest = Path("app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
if "BOOT_COMPLETED" in manifest:
    raise SystemExit("Unexpected boot receiver detected; manual review required.")
if "AlarmWakeReceiver" not in manifest:
    raise SystemExit("Expected existing alarm/watchdog receiver missing; source revision changed.")
print("Patch applied: persistent notification now has Stop action; manifest has no BOOT_COMPLETED receiver.")
