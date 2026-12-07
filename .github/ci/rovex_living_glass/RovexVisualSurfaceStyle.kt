package com.localqbank.library

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.RippleDrawable
import android.view.View

/**
 * Living Glass material system. It emulates frosted acrylic with bounded alpha, progressive
 * colour layers, a localized light bloom and a restrained contour rim. It deliberately avoids
 * per-frame blur, bitmap snapshots and continuous invalidation on scrolling surfaces.
 */
object RovexVisualSurfaceStyle {
    private fun radiusPx(context: Context, radiusDp: Float): Float =
        radiusDp.coerceIn(8f, 30f) * context.resources.displayMetrics.density

    fun glass(context: Context, radiusDp: Float, prominent: Boolean = false): Drawable {
        val density = context.resources.displayMetrics.density
        val radius = radiusPx(context, radiusDp)
        if (!RovexSurfaceSettings.isGlassEnabled(context)) {
            val solid = if (ThemeManager.isDark(context)) RovexVisualColors.elevated(context) else RovexVisualColors.surface(context)
            return GradientDrawable().apply {
                cornerRadius = radius
                setColor(solid)
                setStroke(density.coerceAtLeast(1f).toInt(), RovexVisualColors.border(context, prominent))
            }
        }

        val base = RovexVisualColors.glassBase(context, prominent)
        val tint = RovexVisualColors.glassTint(context, prominent)
        val sheenColor = RovexVisualColors.glassSheen(context)
        val shadow = RovexVisualColors.glassShadow(context)
        val accent = ThemeManager.accent(context)

        val body = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            base,
            Color.argb((Color.alpha(base) * .96f).toInt(), Color.red(base), Color.green(base), Color.blue(base)),
            base
        )).apply { cornerRadius = radius }
        val colourWash = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            tint,
            Color.argb((Color.alpha(tint) * .42f).toInt(), Color.red(tint), Color.green(tint), Color.blue(tint)),
            Color.TRANSPARENT
        )).apply { cornerRadius = radius }
        val lightFalloff = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(
            sheenColor, Color.TRANSPARENT, shadow
        )).apply { cornerRadius = radius }
        val rim = GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            cornerRadius = radius
            setStroke(density.coerceAtLeast(1f).toInt(), Color.argb(if (ThemeManager.isDark(context)) 82 else 105, 255, 255, 255))
        }
        return LayerDrawable(arrayOf(body, colourWash, lightFalloff, rim, RovexGlassOpticsDrawable(context, accent, radius)))
    }

    /** Platform ripple is layered over, not substituted for, the glass material. */
    fun interactiveGlass(context: Context, radiusDp: Float, prominent: Boolean = false): Drawable {
        val radius = radiusPx(context, radiusDp)
        val mask = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = radius }
        return RippleDrawable(
            ColorStateList.valueOf(RovexVisualColors.controlRipple(context)),
            glass(context, radiusDp, prominent),
            mask
        )
    }

    /** Accent-selected capsule for navigation and segmented controls. */
    fun selection(context: Context, radiusDp: Float): Drawable {
        val radius = radiusPx(context, radiusDp)
        if (!RovexSurfaceSettings.isGlassEnabled(context)) {
            return GradientDrawable().apply {
                cornerRadius = radius
                setColor(RovexVisualColors.navSelected(context))
                setStroke(context.resources.displayMetrics.density.coerceAtLeast(1f).toInt(), RovexVisualColors.border(context, true))
            }
        }
        val accent = ThemeManager.accent(context)
        val secondary = ThemeManager.accentSecondary(context)
        val fill = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            Color.argb(if (ThemeManager.isDark(context)) 64 else 48, Color.red(accent), Color.green(accent), Color.blue(accent)),
            Color.argb(if (ThemeManager.isDark(context)) 30 else 22, Color.red(secondary), Color.green(secondary), Color.blue(secondary))
        )).apply { cornerRadius = radius }
        val rim = GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            cornerRadius = radius
            setStroke(context.resources.displayMetrics.density.coerceAtLeast(1f).toInt(), Color.argb(132, Color.red(accent), Color.green(accent), Color.blue(accent)))
        }
        return LayerDrawable(arrayOf(glass(context, radiusDp, false), fill, rim, RovexGlassOpticsDrawable(context, accent, radius)))
    }

    fun apply(view: View, context: Context, radiusDp: Float, prominent: Boolean = false, touch: Boolean = true) {
        val interactive = touch && (view.isClickable || view.hasOnClickListeners())
        view.background = if (interactive) interactiveGlass(context, radiusDp, prominent) else glass(context, radiusDp, prominent)
        if (interactive) RovexTouchFeedback.bind(view)
    }
}

/** Static optical highlights are calculated when bounds change; draw() performs no allocation. */
private class RovexGlassOpticsDrawable(
    context: Context,
    private val accent: Int,
    private val radiusPx: Float
) : Drawable() {
    private val density = context.resources.displayMetrics.density
    private val dark = ThemeManager.isDark(context)
    private val highlightColor = RovexVisualColors.glassHighlight(context)
    private val accentColor = RovexVisualColors.glassTint(context, true)
    private val reflection = Paint(Paint.ANTI_ALIAS_FLAG)
    private val contour = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }
    private val rect = RectF()
    private val clip = Path()
    private var radial: RadialGradient? = null
    private var diagonal: LinearGradient? = null
    private var contourShader: LinearGradient? = null
    private var drawableAlpha = 255
    private var cornerRadius = 4f

    override fun onBoundsChange(bounds: android.graphics.Rect) {
        super.onBoundsChange(bounds)
        val inset = density * .75f
        rect.set(bounds.left + inset, bounds.top + inset, bounds.right - inset, bounds.bottom - inset)
        clip.reset()
        if (rect.width() < 4f || rect.height() < 4f) {
            radial = null
            diagonal = null
            contourShader = null
            return
        }
        cornerRadius = radiusPx.coerceAtMost(minOf(rect.width(), rect.height()) / 2f).coerceAtLeast(4f)
        clip.addRoundRect(rect, cornerRadius, cornerRadius, Path.Direction.CW)
        val bloomX = rect.left + rect.width() * .22f
        val bloomY = rect.top + rect.height() * .06f
        radial = RadialGradient(
            bloomX, bloomY, maxOf(rect.width(), rect.height()) * .72f,
            intArrayOf(highlightColor, accentColor, Color.TRANSPARENT),
            floatArrayOf(0f, .34f, 1f), Shader.TileMode.CLAMP
        )
        diagonal = LinearGradient(
            rect.left, rect.top, rect.right, rect.bottom,
            intArrayOf(Color.argb(if (dark) 28 else 34, 255, 255, 255), Color.TRANSPARENT, Color.argb(if (dark) 18 else 13, 255, 255, 255)),
            floatArrayOf(0f, .48f, 1f), Shader.TileMode.CLAMP
        )
        contourShader = LinearGradient(
            rect.left, rect.top, rect.right, rect.bottom,
            intArrayOf(Color.argb(if (dark) 118 else 138, 255, 255, 255), Color.argb(74, Color.red(accent), Color.green(accent), Color.blue(accent)), Color.argb(if (dark) 42 else 32, 255, 255, 255)),
            floatArrayOf(0f, .56f, 1f), Shader.TileMode.CLAMP
        )
    }

    override fun draw(canvas: Canvas) {
        if (rect.width() < 4f || rect.height() < 4f) return
        val save = canvas.save()
        canvas.clipPath(clip)

        reflection.shader = radial
        reflection.alpha = drawableAlpha
        canvas.drawRect(rect, reflection)
        reflection.shader = diagonal
        canvas.drawRect(rect, reflection)
        reflection.shader = null

        contour.shader = contourShader
        contour.strokeWidth = density.coerceAtLeast(1f) * .9f
        contour.alpha = drawableAlpha
        canvas.drawRoundRect(rect, cornerRadius, cornerRadius, contour)
        contour.shader = null

        // Short specular edge: it gives the surface a glass lip without a neon outline.
        contour.color = Color.WHITE
        contour.strokeWidth = density.coerceAtLeast(1f) * .8f
        contour.alpha = (if (dark) 92 else 112) * drawableAlpha / 255
        val y = rect.top + density
        canvas.drawLine(rect.left + cornerRadius * .72f, y, rect.right - cornerRadius * 1.15f, y, contour)
        canvas.restoreToCount(save)
    }

    override fun setAlpha(alpha: Int) {
        drawableAlpha = alpha.coerceIn(0, 255)
        invalidateSelf()
    }

    override fun setColorFilter(colorFilter: android.graphics.ColorFilter?) {
        reflection.colorFilter = colorFilter
        contour.colorFilter = colorFilter
        invalidateSelf()
    }

    @Deprecated("Deprecated by Android")
    override fun getOpacity(): Int = android.graphics.PixelFormat.TRANSLUCENT
}
