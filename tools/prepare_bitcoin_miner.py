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



// Diagnostic build #10: stop MainActivity after native checks and show a minimal screen.
// This isolates any crash in dashboard fragments, chart setup, or later UI lifecycle code.
main_activity = Path("app/src/main/kotlin/com/btcminer/android/MainActivity.kt")
main_source = main_activity.read_text(encoding="utf-8")
main_marker = """        )

        binding.buttonConfig.setOnClickListener {"""
main_replacement = """        )

        // Temporary isolation screen: native library and SHA-256 have already been tested.
        val diagnosticText = android.widget.TextView(this).apply {
            text = "BTC Miner diagnostic\\n\\nNative miner: ${NativeMiner.nativeVersion()}\\nSHA-256: ${if (phase2Ok) "OK" else "FAIL"}\\n\\nStartup test screen is running."
            setTextColor(android.graphics.Color.WHITE)
            textSize = 20f
            gravity = android.view.Gravity.CENTER
            setPadding(32, 32, 32, 32)
            setBackgroundColor(android.graphics.Color.rgb(18, 18, 18))
        }
        setContentView(diagnosticText)
        return

        binding.buttonConfig.setOnClickListener {"""
if main_source.count(main_marker) != 1:
    raise SystemExit(f"Expected one MainActivity diagnostic insertion point, found {main_source.count(main_marker)}; refusing to patch.")
if "Temporary isolation screen: native library and SHA-256" not in main_source:
    main_source = main_source.replace(main_marker, main_replacement, 1)
    main_activity.write_text(main_source, encoding="utf-8")
print("Diagnostic patch applied: MainActivity now stops after native checks and displays a minimal screen.")
