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


# Align GPU local-size clamping with the pinned source's regression tests:
# power-of-two buckets below the device limit, but the aligned device ceiling
# when the requested value reaches/exceeds that limit.
config = Path("app/src/main/kotlin/com/btcminer/android/config/MiningConfig.kt")
config_source = config.read_text(encoding="utf-8")
old_clamp = """        /** Round down to step 32 and clamp to [GPU_LOCAL_SIZE_X_MIN, deviceMax aligned]. */
        fun clampGpuLocalSizeX(value: Int, deviceMax: Int): Int {
            val maxAligned = (deviceMax.coerceAtLeast(GPU_LOCAL_SIZE_X_MIN) / GPU_LOCAL_SIZE_X_STEP) * GPU_LOCAL_SIZE_X_STEP
            val clamped = value.coerceIn(GPU_LOCAL_SIZE_X_MIN, maxAligned.coerceAtLeast(GPU_LOCAL_SIZE_X_MIN))
            return (clamped / GPU_LOCAL_SIZE_X_STEP) * GPU_LOCAL_SIZE_X_STEP
        }"""
new_clamp = """        /** Use power-of-two buckets below the device ceiling; never exceed its step-32 aligned limit. */
        fun clampGpuLocalSizeX(value: Int, deviceMax: Int): Int {
            val maxAligned = (deviceMax.coerceAtLeast(GPU_LOCAL_SIZE_X_MIN) / GPU_LOCAL_SIZE_X_STEP) * GPU_LOCAL_SIZE_X_STEP
            val safeMax = maxAligned.coerceAtLeast(GPU_LOCAL_SIZE_X_MIN)
            if (value >= deviceMax) return safeMax
            val requested = value.coerceAtLeast(GPU_LOCAL_SIZE_X_MIN)
            val powerOfTwo = Integer.highestOneBit(requested)
            return powerOfTwo.coerceAtLeast(GPU_LOCAL_SIZE_X_MIN).coerceAtMost(safeMax)
        }"""
if config_source.count(old_clamp) != 1:
    raise SystemExit("Expected exact original GPU clamp implementation once; refusing to patch.")
if "Use power-of-two buckets below the device ceiling" not in config_source:
    config_source = config_source.replace(old_clamp, new_clamp, 1)
    config.write_text(config_source, encoding="utf-8")
print("Patch applied: GPU local-size clamp now matches the existing regression-test expectations.")

manifest = Path("app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
if "BOOT_COMPLETED" in manifest:
    raise SystemExit("Unexpected boot receiver detected; manual review required.")
if "AlarmWakeReceiver" not in manifest:
    raise SystemExit("Expected existing alarm/watchdog receiver missing; source revision changed.")
print("Patch applied: persistent notification now has Stop action; manifest has no BOOT_COMPLETED receiver.")

# Diagnostic build only: bypass the optional OpenGL Digital Rain renderer.
# Keep the view API compatible while avoiding EGL context and GL-thread startup.
gl_view = Path("app/src/main/kotlin/com/btcminer/android/ui/digitalrain/gl/DigitalRainGlView.kt")
gl_source = gl_view.read_text(encoding="utf-8")
if "class DigitalRainGlView" not in gl_source or "setRenderer(renderer)" not in gl_source:
    raise SystemExit("Expected pinned DigitalRainGlView implementation; refusing diagnostic patch.")
diagnostic_gl_view = """/*
 * Diagnostic build: OpenGL Digital Rain is disabled to isolate graphics startup.
 * This view keeps MainActivity's API but creates no EGL context or GL thread.
 */
package com.btcminer.android.ui.digitalrain.gl

import android.content.Context
import android.graphics.Bitmap
import android.opengl.GLSurfaceView
import android.util.AttributeSet
import com.btcminer.android.ui.digitalrain.DigitalRainSettings

class DigitalRainGlView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
) : GLSurfaceView(context, attrs) {

    var onGpuInitFailedListener: (() -> Unit)? = null

    fun applySettings(settings: DigitalRainSettings) {
        // Disabled for this diagnostic build.
    }

    fun setSatoshiBackdrop(bitmap: Bitmap?, showPortrait: Boolean, flashWhite: Boolean) {
        // Disabled for this diagnostic build.
    }

    fun startRain() {
        // Disabled for this diagnostic build.
    }

    fun stopRain() {
        // Disabled for this diagnostic build.
    }
}
"""
gl_view.write_text(diagnostic_gl_view, encoding="utf-8")
print("Diagnostic patch applied: OpenGL EGL/renderer startup bypassed.")



# MainActivity diagnostic early-return removed for staged UI startup test.
print("Diagnostic patch applied: original MainActivity initialization restored; OpenGL remains disabled.")

# Add ordered startup checkpoints to locate the last successful MainActivity stage.
main_activity = Path("app/src/main/kotlin/com/btcminer/android/MainActivity.kt")
main_source = main_activity.read_text(encoding="utf-8")
startup_checkpoints = [
    ("        setContentView(binding.root)\n", """        setContentView(binding.root)
        Toast.makeText(this, "Checkpoint A: layout loaded", Toast.LENGTH_SHORT).show()
"""),
    ("        binding.buttonStopMining.setOnClickListener { onStopMiningClicked() }\n", """        binding.buttonStopMining.setOnClickListener { onStopMiningClicked() }
        Toast.makeText(this, "Checkpoint B: controls ready", Toast.LENGTH_SHORT).show()
"""),
    ("        binding.chartPager.setCurrentItem(0, false)\n", """        binding.chartPager.setCurrentItem(0, false)
        Toast.makeText(this, "Checkpoint C: pagers ready", Toast.LENGTH_SHORT).show()
"""),
    ("        applyDigitalRainSettings()\n\n        binding.dashboardHeaderRow.viewTreeObserver.addOnGlobalLayoutListener(dashboardHeaderGlobalLayoutListener)\n", """        applyDigitalRainSettings()
        Toast.makeText(this, "Checkpoint D: rain settings applied", Toast.LENGTH_SHORT).show()

        binding.dashboardHeaderRow.viewTreeObserver.addOnGlobalLayoutListener(dashboardHeaderGlobalLayoutListener)
"""),
    ("        lastBitcoinAddress = configRepository.getConfig().bitcoinAddress.trim()\n", """        lastBitcoinAddress = configRepository.getConfig().bitcoinAddress.trim()
        Toast.makeText(this, "Checkpoint E: onCreate complete", Toast.LENGTH_SHORT).show()
"""),
    ("    override fun onStart() {\n        super.onStart()\n", """    override fun onStart() {
        super.onStart()
        Toast.makeText(this, "Checkpoint F: onStart reached", Toast.LENGTH_SHORT).show()
"""),
]
for before, after in startup_checkpoints:
    if main_source.count(before) != 1:
        raise SystemExit("Expected one MainActivity checkpoint anchor; refusing to patch: " + before)
    main_source = main_source.replace(before, after, 1)
main_activity.write_text(main_source, encoding="utf-8")
print("Diagnostic patch applied: six ordered MainActivity startup checkpoints added.")
