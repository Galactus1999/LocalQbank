#!/usr/bin/env python3
"""Pixel Expressive theme and study-shell overlay for pinned v8.3.735 source."""
from pathlib import Path
import sys
B=Path("app/src/main/java/com/localqbank/library")
K="$"+"{keyName}"
def once(p,o,n,label):
 s=p.read_text(encoding="utf-8"); c=s.count(o)
 if c==0 and n in s:return
 if c!=1:raise SystemExit(f"FATAL {label}: expected one anchor, found {c}")
 p.write_text(s.replace(o,n,1),encoding="utf-8")
def patch(root):
 gradle=root/"app/build.gradle.kts"; g=gradle.read_text(encoding="utf-8")
 if 'versionCode = 822' in g and 'versionName = "8.3.736"' in g:
  f=(root/B/"FlashcardStudyActivity.kt").read_text(encoding="utf-8")
  p=(root/B/"RovexPremiumPalette.kt").read_text(encoding="utf-8")
  q=(root/B/"QuizLayoutBuilder.kt").read_text(encoding="utf-8")
  t=(root/B/"ThemeManager.kt").read_text(encoding="utf-8")
  d=(root/B/"RovexPixelExpressiveDrawable.kt").read_text(encoding="utf-8")
  v=(root/B/"RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
  b=(root/B/"RovexVisualButtonStyle.kt").read_text(encoding="utf-8")
  test=root/"app/src/test/java/com/localqbank/library/RovexPixelExpressiveUiRegressionSourceTest.kt"
  complete=(
   "tertiary = rgb(218,88,76)" in p and "tertiary = rgb(255,153,132)" in p and
   "canvas.drawPath" in d and "RovexPixelExpressiveDrawable(c)" in t and
   "background = RovexVisualSurfaceStyle.glass(context, 17f, true)" not in q and
   "background = RovexVisualSurfaceStyle.glass(context, 15f, false)" not in q and
   "GradientDrawable(GradientDrawable.Orientation.TL_BR" in v and
   "ThemeManager.get(context) == ThemeManager.PIXEL" in b and
   "setMargins(dp(58),0,0,0)" in f and
   'installMovableToggle(bookmark,"bookmark",0.025f' in f and
   'installMovableToggle(mark,"mark",0.025f' in f and
   'toggle_'+K+'_x_v2' in f and 'button("SKIP"' not in f and
   "LinearLayout.LayoutParams(-1,dp(50))" in f and test.is_file()
  )
  if complete:
   print("PASS: v8.3.736 overlay already applied");return
  raise SystemExit("FATAL: partial v8.3.736 overlay; refusing to skip missing transformations")
 if 'versionCode = 821' not in g or 'versionName = "8.3.735"' not in g:raise SystemExit("FATAL unexpected source baseline")
 gradle.write_text(g.replace('versionCode = 821','versionCode = 822',1).replace('versionName = "8.3.735"','versionName = "8.3.736"',1),encoding="utf-8")
 p=root/B/"RovexPremiumPalette.kt";s=p.read_text(encoding="utf-8")
 a=s.index('    /** Pixel-inspired Material 3 palette:');z=s.index('    private fun clinical(d: Boolean)',a)
 pixel='''    /** Pixel Material 3 Expressive: vivid blue, teal, coral and amber over chromatic surfaces. */
    private fun pixel(d: Boolean) = if (!d) roles(
        bg = rgb(244,248,255), surface = rgb(255,255,255), container = rgb(231,241,255), elevated = rgb(250,252,255),
        primary = rgb(35,104,235), onPrimary = Color.WHITE, primaryContainer = rgb(211,229,255), onPrimaryContainer = rgb(12,48,112),
        secondary = rgb(0,139,145), tertiary = rgb(218,88,76), onSurface = rgb(24,37,62), onVariant = rgb(74,94,125),
        outline = rgb(177,198,226), outlineStrong = rgb(112,143,184),
        success = rgb(0,132,91), onSuccess = Color.WHITE, successContainer = rgb(211,245,229), onSuccessContainer = rgb(0,73,49),
        error = rgb(190,55,61), onError = Color.WHITE, errorContainer = rgb(255,224,220), onErrorContainer = rgb(116,28,30),
        warning = rgb(155,99,0), onWarning = Color.WHITE, warningContainer = rgb(255,238,193), onWarningContainer = rgb(92,57,0),
        info = rgb(0,119,190), infoContainer = rgb(214,240,255), selected = rgb(209,231,255),
        nav = rgb(247,250,255), navSelected = rgb(205,228,255), navOn = rgb(11,54,123)
    ) else roles(
        bg = rgb(15,27,48), surface = rgb(22,38,64), container = rgb(31,52,84), elevated = rgb(40,64,100),
        primary = rgb(137,184,255), onPrimary = rgb(5,42,96), primaryContainer = rgb(36,75,132), onPrimaryContainer = rgb(221,237,255),
        secondary = rgb(89,220,210), tertiary = rgb(255,153,132), onSurface = rgb(235,243,255), onVariant = rgb(183,204,233),
        outline = rgb(78,107,148), outlineStrong = rgb(119,153,199),
        success = rgb(105,226,174), onSuccess = rgb(0,49,33), successContainer = rgb(18,78,58), onSuccessContainer = rgb(187,255,220),
        error = rgb(255,155,150), onError = rgb(83,18,22), errorContainer = rgb(100,35,39), onErrorContainer = rgb(255,220,215),
        warning = rgb(255,205,105), onWarning = rgb(65,42,0), warningContainer = rgb(86,62,18), onWarningContainer = rgb(255,230,174),
        info = rgb(117,207,255), infoContainer = rgb(20,66,103), selected = rgb(39,78,132),
        nav = rgb(20,36,61), navSelected = rgb(42,82,137), navOn = rgb(225,240,255)
    )

'''
 s=s[:a]+pixel+s[z:]
 old='''        val a1 = "accent1"
        val a2 = "accent2"
        val a3 = "accent3"
        val n1 = "neutral1"
        val n2 = "neutral2"
        val primary = systemTone(a1, if (dark) 200 else 600) ?: return fallback
        val onPrimary = systemTone(a1, if (dark) 800 else 0) ?: return fallback
        val primaryContainer = systemTone(a1, if (dark) 700 else 100) ?: return fallback
        val onPrimaryContainer = systemTone(a1, if (dark) 100 else 900) ?: return fallback
        val secondary = systemTone(a2, if (dark) 200 else 600) ?: return fallback
        val tertiary = systemTone(a3, if (dark) 200 else 600) ?: return fallback
        val background = systemTone(n1, if (dark) 900 else 10) ?: return fallback
        val surface = systemTone(n1, if (dark) 800 else 0) ?: return fallback
        val container = systemTone(n1, if (dark) 700 else 50) ?: return fallback
        val elevated = systemTone(n2, if (dark) 800 else 50) ?: return fallback
        val onSurface = systemTone(n1, if (dark) 100 else 900) ?: return fallback
        val onVariant = systemTone(n2, if (dark) 200 else 700) ?: return fallback
        val outline = systemTone(n2, if (dark) 500 else 300) ?: return fallback
        val outlineStrong = systemTone(n2, if (dark) 400 else 500) ?: outline
        val selected = primaryContainer
        return fallback.copy(
            background = background, surface = surface, surfaceContainer = container,
            surfaceElevated = elevated, primary = primary,
            onPrimary = if (RovexContrastPolicy.contrastRatio(onPrimary, primary) >= 4.5) onPrimary else RovexContrastPolicy.onColor(primary),
            primaryContainer = primaryContainer,
            onPrimaryContainer = if (RovexContrastPolicy.contrastRatio(onPrimaryContainer, primaryContainer) >= 4.5) onPrimaryContainer else RovexContrastPolicy.onColor(primaryContainer),
            secondary = secondary, tertiary = tertiary, onSurface = onSurface,
            onSurfaceVariant = onVariant, outline = outline, outlineStrong = outlineStrong,
            info = secondary, infoContainer = container, selectedContainer = selected,
            navSurface = surface, navSelected = selected,
            navOnSelected = RovexContrastPolicy.onColor(selected)
        )
'''
 new='''        val primary = systemTone("accent1", if (dark) 200 else 600) ?: return fallback
        val onPrimary = systemTone("accent1", if (dark) 800 else 0) ?: return fallback
        val primaryContainer = systemTone("accent1", if (dark) 700 else 100) ?: return fallback
        val onPrimaryContainer = systemTone("accent1", if (dark) 100 else 900) ?: return fallback
        return fallback.copy(
            primary = primary,
            onPrimary = if (RovexContrastPolicy.contrastRatio(onPrimary, primary) >= 4.5) onPrimary else RovexContrastPolicy.onColor(primary),
            primaryContainer = primaryContainer,
            onPrimaryContainer = if (RovexContrastPolicy.contrastRatio(onPrimaryContainer, primaryContainer) >= 4.5) onPrimaryContainer else RovexContrastPolicy.onColor(primaryContainer)
        )
'''
 if s.count(old)!=1:raise SystemExit(f"FATAL dynamic palette anchor count {s.count(old)}")
 p.write_text(s.replace(old,new,1),encoding="utf-8")
 once(root/B/"ThemeManager.kt",'        val bitmap = custom ?: bundled ?: return base\n','''        if (selectedTheme == PIXEL && custom == null && bundled == null) {
            return LayerDrawable(arrayOf(base, RovexPixelExpressiveDrawable(c)))
        }
        val bitmap = custom ?: bundled ?: return base
''',"Pixel background")
 (root/B/"RovexPixelExpressiveDrawable.kt").write_text('''package com.localqbank.library
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.drawable.Drawable
/** Static expressive geometry; bounds and paths are prepared outside draw(). */
internal class RovexPixelExpressiveDrawable(context: Context) : Drawable() {
 private val density=context.resources.displayMetrics.density
 private val roles=ThemeManager.colorRoles(context)
 private val paint=Paint(Paint.ANTI_ALIAS_FLAG).apply{style=Paint.Style.FILL}
 private val circle=RectF(); private val capsule=RectF(); private val tile=RectF(); private val blob=Path()
 private var drawableAlpha=255
 override fun onBoundsChange(bounds:android.graphics.Rect){
  super.onBoundsChange(bounds);val w=bounds.width().toFloat();val h=bounds.height().toFloat()
  circle.set(w*.77f,h*.055f,w*1.08f,h*.205f);capsule.set(-w*.10f,h*.43f,w*.17f,h*.49f);tile.set(w*.76f,h*.76f,w*1.04f,h*.88f)
  blob.reset();blob.moveTo(w*.03f,h*.88f);blob.cubicTo(w*.11f,h*.78f,w*.22f,h*.82f,w*.24f,h*.94f);blob.cubicTo(w*.17f,h*1.02f,w*.06f,h*1.01f,w*.03f,h*.88f);blob.close()
 }
 override fun draw(canvas:Canvas){
  val save=canvas.save();paint.color=roles.secondary;paint.alpha=44*drawableAlpha/255;canvas.drawOval(circle,paint)
  paint.color=roles.tertiary;paint.alpha=38*drawableAlpha/255;canvas.drawRoundRect(capsule,28f*density,28f*density,paint)
  paint.color=roles.info;paint.alpha=34*drawableAlpha/255;canvas.rotate(-18f,tile.centerX(),tile.centerY());canvas.drawRoundRect(tile,22f*density,22f*density,paint);canvas.rotate(18f,tile.centerX(),tile.centerY())
  paint.color=roles.warning;paint.alpha=30*drawableAlpha/255;canvas.drawPath(blob,paint);canvas.restoreToCount(save)
 }
 override fun setAlpha(alpha:Int){drawableAlpha=alpha.coerceIn(0,255);invalidateSelf()}
 override fun setColorFilter(colorFilter:android.graphics.ColorFilter?){paint.colorFilter=colorFilter;invalidateSelf()}
 @Deprecated("Deprecated by Android") override fun getOpacity():Int=android.graphics.PixelFormat.TRANSLUCENT
}
''',encoding="utf-8")
 surface=root/B/"RovexVisualSurfaceStyle.kt"
 once(surface,'''            return GradientDrawable().apply {
                cornerRadius = radius
                setColor(if (prominent) roles.surfaceElevated else roles.surfaceContainer)
                setStroke((density * if (prominent) 1.15f else 0.75f).toInt().coerceAtLeast(1), roles.outline)
            }
''','''            return GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
                if (prominent) roles.surfaceElevated else roles.surfaceContainer,
                if (prominent) roles.surface else roles.surfaceElevated
            )).apply { cornerRadius = radius }
''',"Pixel surface border")
 once(surface,'''                setColor(roles.navSelected)
                setStroke(context.resources.displayMetrics.density.coerceAtLeast(1f).toInt(), roles.primary)
''','''                colors = intArrayOf(roles.navSelected, roles.primaryContainer)
''',"Pixel selection border")
 s=surface.read_text(encoding="utf-8").replace('''            return GradientDrawable().apply {
                cornerRadius = radius
                colors = intArrayOf(roles.navSelected, roles.primaryContainer)
            }
''','''            return GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(roles.navSelected, roles.primaryContainer)).apply { cornerRadius = radius }
''',1)
 surface.write_text(s,encoding="utf-8")
 button=root/B/"RovexVisualButtonStyle.kt"
 once(button,'''        val fill = GradientDrawable().apply {
            setColor(if (emphasized) RovexVisualColors.accentFill(context) else RovexVisualColors.controlFill(context))
            cornerRadius = radius
            setStroke((1f * density).toInt().coerceAtLeast(1), RovexVisualColors.border(context, emphasized))
        }
''','''        val fill = if (ThemeManager.get(context) == ThemeManager.PIXEL && !emphasized) {
            GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(RovexVisualColors.controlFill(context), RovexVisualColors.elevated(context))).apply { cornerRadius = radius }
        } else GradientDrawable().apply {
            setColor(if (emphasized) RovexVisualColors.accentFill(context) else RovexVisualColors.controlFill(context))
            cornerRadius = radius
            if (ThemeManager.get(context) != ThemeManager.PIXEL) setStroke((1f * density).toInt().coerceAtLeast(1), RovexVisualColors.border(context, emphasized))
        }
''',"Pixel button border")
 quiz=root/B/"QuizLayoutBuilder.kt"
 once(quiz,'            background = RovexVisualSurfaceStyle.glass(context, 17f, true)\n            elevation = dp(1).toFloat()\n','            background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)\n            elevation = 0f\n',"quiz header wrapper")
 once(quiz,'            background = RovexVisualSurfaceStyle.glass(context, 15f, false)\n','            background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)\n',"quiz progress wrapper")
 once(quiz,'            background=RovexVisualSurfaceStyle.glass(context,20f,true)\n','            background=android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)\n',"quiz footer wrapper")
 once(quiz,'            background = RovexVisualSurfaceStyle.glass(context,20f,true)\n            elevation = dp(4).toFloat()\n','            background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)\n            elevation = 0f\n',"quiz action bar wrapper")
 flash=root/B/"FlashcardStudyActivity.kt"
 once(flash,'        cardFrame.addView(cardView,FrameLayout.LayoutParams(-1,-1))\n','        cardFrame.addView(cardView,FrameLayout.LayoutParams(-1,-1).apply{setMargins(dp(58),0,0,0)})\n',"reserve left options rail")
 once(flash,'            setBackgroundColor(ThemeManager.elevated(this@FlashcardStudyActivity))\n','''            background = GradientDrawable().apply { setColor(ThemeManager.elevated(this@FlashcardStudyActivity)); cornerRadius = dp(22).toFloat() }
            setBackgroundColor(android.graphics.Color.TRANSPARENT)
            clipToOutline = true
            outlineProvider = android.view.ViewOutlineProvider.BACKGROUND
''',"flashcard rounded surface")
 once(flash,'''        cardFrame.addView(bookmark,FrameLayout.LayoutParams(dp(48),dp(48),Gravity.TOP or Gravity.END).apply{setMargins(0,dp(8),dp(8),0)})
        cardFrame.addView(mark,FrameLayout.LayoutParams(dp(48),dp(48),Gravity.TOP or Gravity.END).apply{setMargins(0,dp(60),dp(8),0)})
        installMovableToggle(bookmark,"bookmark",0.90f,0.06f,cardFrame)
        installMovableToggle(mark,"mark",0.90f,0.16f,cardFrame)
''','''        cardFrame.addView(bookmark,FrameLayout.LayoutParams(dp(44),dp(44),Gravity.TOP or Gravity.START).apply{setMargins(dp(8),dp(8),0,0)})
        cardFrame.addView(mark,FrameLayout.LayoutParams(dp(44),dp(44),Gravity.TOP or Gravity.START).apply{setMargins(dp(8),dp(60),0,0)})
        installMovableToggle(bookmark,"bookmark",0.025f,0.06f,cardFrame)
        installMovableToggle(mark,"mark",0.025f,0.16f,cardFrame)
''',"left flashcard controls")
 oldx=f'''            val savedX=prefs.getFloat("toggle_{K}_x",Float.NaN)
            val savedY=prefs.getFloat("toggle_{K}_y",Float.NaN)
'''
 newx=f'''            val savedX=prefs.getFloat("toggle_{K}_x_v2",Float.NaN)
            val savedY=prefs.getFloat("toggle_{K}_y_v2",Float.NaN)
'''
 once(flash,oldx,newx,"left position namespace")
 oldsave=f'''                        prefs.edit().putFloat("toggle_{K}_x",point.x).putFloat("toggle_{K}_y",point.y).apply()
'''
 newsave=f'''                        prefs.edit().putFloat("toggle_{K}_x_v2",point.x).putFloat("toggle_{K}_y_v2",point.y).apply()
'''
 once(flash,oldsave,newsave,"left position persistence")
 oldfooter='''        ratingRow=LinearLayout(this).apply{
            orientation=LinearLayout.VERTICAL
            setPadding(dp(8),dp(3),dp(8),dp(4))
            background=RovexVisualSurfaceStyle.glass(this@FlashcardStudyActivity,16f,true)
            visibility=LinearLayout.GONE
        }
        val skipRow=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL;gravity=Gravity.END}
        val skip=button("SKIP",Color.rgb(86,96,104)){nextCard()}
        skip.textSize=12f
        skipRow.addView(skip,LinearLayout.LayoutParams(dp(72),dp(48)))
        ratingRow.addView(skipRow,LinearLayout.LayoutParams(-1,dp(48)).apply{setMargins(0,0,0,dp(2))})
        val ratingButtons=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL}
        val ratingLabels=arrayOf("AGAIN\\n10m","HARD\\n1d","GOOD\\n3d","EASY\\n7d")
        val roles=ThemeManager.colorRoles(this@FlashcardStudyActivity)
        val fills=intArrayOf(roles.errorContainer,roles.warningContainer,roles.infoContainer,roles.selectedContainer)
        for(i in 0..3){val r=button(ratingLabels[i],fills[i]){if(it.isEnabled){it.isEnabled=false;rateAndNext(i+1)}};r.textSize=12f;ratingButtons.addView(r,LinearLayout.LayoutParams(0,dp(48),1f).apply{if(i>0)setMargins(dp(4),0,0,0)})}
        ratingRow.addView(ratingButtons,LinearLayout.LayoutParams(-1,dp(48)))
        root.addView(ratingRow)
'''
 newfooter='''        ratingRow=LinearLayout(this).apply{
            orientation=LinearLayout.HORIZONTAL
            gravity=Gravity.CENTER_VERTICAL
            setPadding(dp(8),dp(2),dp(8),dp(5))
            background=android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT)
            visibility=LinearLayout.GONE
        }
        val ratingLabels=arrayOf("AGAIN\\n10m","HARD\\n1d","GOOD\\n3d","EASY\\n7d")
        val roles=ThemeManager.colorRoles(this@FlashcardStudyActivity)
        val fills=intArrayOf(roles.errorContainer,roles.warningContainer,roles.infoContainer,roles.selectedContainer)
        for(i in 0..3){
            val r=button(ratingLabels[i],fills[i]){if(it.isEnabled){it.isEnabled=false;rateAndNext(i+1)}}
            r.textSize=11.5f
            r.background=GradientDrawable().apply{setColor(fills[i]);cornerRadius=dp(16).toFloat()}
            r.elevation=dp(2).toFloat()
            ratingRow.addView(r,LinearLayout.LayoutParams(0,dp(42),1f).apply{if(i>0)setMargins(dp(5),0,0,0)})
        }
        root.addView(ratingRow,LinearLayout.LayoutParams(-1,dp(50)))
'''
 start_token = "        ratingRow=LinearLayout(this).apply{\n"
 end_token = "        AdaptiveTypographyManager.apply(root)\n"
 source = flash.read_text(encoding="utf-8")
 if source.count(start_token) != 1:
  raise SystemExit("FATAL compact SRS footer start boundary is ambiguous")
 start = source.index(start_token)
 end = source.find(end_token, start + len(start_token))
 if end < 0:
  raise SystemExit("FATAL compact SRS footer end boundary is missing")
 current_footer = source[start:end]
 if "val skip=button(\"SKIP\"" not in current_footer and "val ratingLabels=" not in current_footer:
  if newfooter.strip() not in current_footer:
   raise SystemExit("FATAL compact SRS footer state is unknown")
 else:
  flash.write_text(source[:start] + newfooter + source[end:], encoding="utf-8")
 test=root/"app/src/test/java/com/localqbank/library/RovexPixelExpressiveUiRegressionSourceTest.kt"
 test.parent.mkdir(parents=True,exist_ok=True)
 test.write_text(r'''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPixelExpressiveUiRegressionSourceTest {
 private fun source(n:String):String { val r=File(System.getProperty("user.dir")); return listOf(File(r,"src/main/java/com/localqbank/library/$n"),File(r,"app/src/main/java/com/localqbank/library/$n")).firstOrNull{it.isFile}?.readText()?:error("Missing $n") }
 @Test fun pixelPaletteIsChromaticAndHasGeometry(){
  val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("tertiary = rgb(218,88,76)"));assertTrue(p.contains("tertiary = rgb(255,153,132)"));assertTrue(p.contains("bg = rgb(15,27,48)"))
  val d=source("RovexPixelExpressiveDrawable.kt");assertTrue(d.contains("canvas.drawOval"));assertTrue(d.contains("canvas.drawRoundRect"));assertTrue(d.contains("canvas.drawPath"))
 }
 @Test fun quizChromeUsesFloatingControls(){
  val q=source("QuizLayoutBuilder.kt");assertTrue(q.contains("tag = \"quiz:header\""));assertTrue(q.contains("tag = \"quiz:footer\""));assertFalse(q.contains("background = RovexVisualSurfaceStyle.glass(context, 17f, true)"));assertFalse(q.contains("background = RovexVisualSurfaceStyle.glass(context, 15f, false)"))
 }
 @Test fun flashcardControlsStartLeftAndFooterHasNoSkip(){
  val f=source("FlashcardStudyActivity.kt");assertTrue(f.contains("installMovableToggle(bookmark,\"bookmark\",0.025f"));assertTrue(f.contains("installMovableToggle(mark,\"mark\",0.025f"));assertTrue(f.contains("setMargins(dp(58),0,0,0)"));assertTrue(f.contains("toggle_"+"$"+"{keyName}_x_v2"));assertFalse(f.contains("button(\"SKIP\""));assertTrue(f.contains("LinearLayout.LayoutParams(-1,dp(50))"))
 }
}
''',encoding="utf-8")
 print("PASS: Pixel Expressive palette/geometry, borderless quiz chrome, left flashcard controls, compact no-Skip SRS footer")
if __name__=="__main__":
 if len(sys.argv)!=2:raise SystemExit("usage: rovex_742_pixel_expressive_ui_overlay.py PROJECT_DIR")
 patch(Path(sys.argv[1]).resolve())
