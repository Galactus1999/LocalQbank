package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPixelExpressiveUiRegressionSourceTest {
 private fun source(n:String):String { val r=File(System.getProperty("user.dir")); return listOf(File(r,"src/main/java/com/localqbank/library/$n"),File(r,"app/src/main/java/com/localqbank/library/$n")).firstOrNull{it.isFile}?.readText()?:error("Missing $n") }
 @Test fun pixelPaletteIsChromaticAndThemeBackgroundRemainsClean(){
  val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("primary = rgb(78,83,194)"));assertTrue(p.contains("secondary = rgb(59,134,157)"));assertTrue(p.contains("tertiary = rgb(111,143,45)"));assertTrue(p.contains("bg = rgb(7,10,17)"));assertTrue(source("ThemeManager.kt").contains("roles.successContainer"));assertTrue(source("ThemeManager.kt").contains("roles.surfaceContainer"))
  assertTrue(source("ThemeManager.kt").contains("val bitmap = custom ?: return base"));assertFalse(source("ThemeManager.kt").contains("RovexPixelExpressiveDrawable"));assertFalse(source("ThemeManager.kt").contains("RovexBundledVisualAssets"))
 }
 @Test fun quizChromeUsesFloatingControls(){
  val q=source("QuizLayoutBuilder.kt");assertTrue(q.contains("tag = \"quiz:header\""));assertTrue(q.contains("tag = \"quiz:footer\""));assertFalse(q.contains("background = RovexVisualSurfaceStyle.glass(context, 17f, true)"));assertFalse(q.contains("background = RovexVisualSurfaceStyle.glass(context, 15f, false)"))
 }
 @Test fun flashcardControlsUseFullWidthAndFooterHasNoSkip(){
  val f=source("FlashcardStudyActivity.kt");assertTrue(f.contains("installMovableToggle(bookmark,\"bookmark\",0.90f"));assertTrue(f.contains("installMovableToggle(mark,\"mark\",0.90f"));assertFalse(f.contains("setMargins(dp(58),0,0,0)"));assertTrue(f.contains("cardFrame.addView(cardView,FrameLayout.LayoutParams(-1,-1))"));assertTrue(f.contains("toggle_"+"$"+"{keyName}_x_v2"));assertFalse(f.contains("button(\"SKIP\""));assertTrue(f.contains("LinearLayout.LayoutParams(-1,dp(56))"))
 }
}
