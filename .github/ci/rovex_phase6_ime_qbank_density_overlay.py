#!/usr/bin/env python3
"""Phase 6: Frankenstein IME visibility and compact, readable QBank subject cards."""
from pathlib import Path
import sys
root = Path(sys.argv[1])

def patch(rel, old, new, label):
    path = root / rel
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count} in {rel}")
    path.write_text(source.replace(old, new, 1))

ren = "app/src/main/java/com/localqbank/library/RenActivity.kt"
dash = "app/src/main/java/com/localqbank/library/RovexSectionDashboardActivity.kt"
manifest = "app/src/main/AndroidManifest.xml"
patch(ren,
'''            setSingleLine(false); minLines=2; maxLines=4; gravity=Gravity.TOP
            setPadding(dp(16),dp(12),dp(16),dp(12))
            background=RovexVisualSurfaceStyle.glass(this@RenActivity,16f,true)
''',
'''            setSingleLine(false); minLines=2; maxLines=4; gravity=Gravity.TOP
            isVerticalScrollBarEnabled = true
            overScrollMode = View.OVER_SCROLL_IF_CONTENT_SCROLLS
            setHorizontallyScrolling(false)
            setPadding(dp(14),dp(9),dp(14),dp(9))
            background=RovexVisualSurfaceStyle.glass(this@RenActivity,16f,true)
''', "Frankenstein multiline editor")
patch(ren,
'''        bottomChrome.addView(input,LinearLayout.LayoutParams(-1,dp(42)).apply{setMargins(0,dp(1),0,dp(3))})
''',
'''        bottomChrome.addView(input,LinearLayout.LayoutParams(-1,-2).apply{setMargins(0,dp(2),0,dp(4))})
        input.minHeight = dp(58)
''', "Frankenstein editor measured height")
patch(manifest,
'''<activity android:name=".RenActivity" android:screenOrientation="unspecified" android:resizeableActivity="true"/>''',
'''<activity android:name=".RenActivity" android:screenOrientation="unspecified" android:resizeableActivity="true" android:windowSoftInputMode="adjustResize"/>''',
"RenActivity IME resize manifest")
patch(dash,
'''    val hero=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(d(16),d(16),d(16),d(14));background=RovexVisualSurfaceStyle.glass(this@RovexSectionDashboardActivity,24f,true)}
''',
'''    val hero=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(d(13),d(12),d(13),d(11));background=RovexVisualSurfaceStyle.glass(this@RovexSectionDashboardActivity,21f,true)}
''', "compact QBank overview hero")
patch(dash,
'''    hero.addView(TextView(this).apply{text="Your study command center";textSize=21f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));setPadding(0,d(4),0,0)})
''',
'''    hero.addView(TextView(this).apply{text="Your study command center";textSize=19f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));setPadding(0,d(3),0,0)})
''', "compact QBank overview heading")
patch(dash,
'''    fun metric(k:String,v:String){val m=LinearLayout(this@RovexSectionDashboardActivity).apply{orientation=LinearLayout.VERTICAL;setPadding(d(8),d(7),d(8),d(7));background=android.graphics.drawable.GradientDrawable().apply{setColor(if(ThemeManager.isDark(this@RovexSectionDashboardActivity))0x18FFFFFF else 0x0F000000);cornerRadius=d(11).toFloat()}};m.addView(TextView(this@RovexSectionDashboardActivity).apply{text=v;textSize=14f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity))});m.addView(TextView(this@RovexSectionDashboardActivity).apply{text=k;textSize=7.5f;setTextColor(ThemeManager.muted(this@RovexSectionDashboardActivity))});row.addView(m,LinearLayout.LayoutParams(0,d(50),1f).apply{rightMargin=d(5)})}
''',
'''    fun metric(k:String,v:String){val m=LinearLayout(this@RovexSectionDashboardActivity).apply{orientation=LinearLayout.VERTICAL;setPadding(d(8),d(5),d(8),d(5));background=android.graphics.drawable.GradientDrawable().apply{setColor(if(ThemeManager.isDark(this@RovexSectionDashboardActivity))0x20FFFFFF else 0x16000000);cornerRadius=d(10).toFloat()}};m.addView(TextView(this@RovexSectionDashboardActivity).apply{text=v;textSize=13f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity))});m.addView(TextView(this@RovexSectionDashboardActivity).apply{text=k;textSize=8.5f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));alpha=0.82f});row.addView(m,LinearLayout.LayoutParams(0,d(42),1f).apply{rightMargin=d(5)})}
''', "QBank overview metric readability and height")
patch(dash,
'''    val shell=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(d(14),d(14),d(12),d(12));background=RovexVisualSurfaceStyle.glass(this@RovexSectionDashboardActivity,20f,true);isClickable=true;isFocusable=true;RovexTouchFeedback.bind(this)}
''',
'''    val shell=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(d(12),d(10),d(10),d(9));background=RovexVisualSurfaceStyle.glass(this@RovexSectionDashboardActivity,18f,true);isClickable=true;isFocusable=true;RovexTouchFeedback.bind(this)}
''', "compact QBank shell")
patch(dash,
'''    head.addView(View(this).apply{background=android.graphics.drawable.GradientDrawable().apply{setColor(fg);cornerRadius=d(3).toFloat()}},LinearLayout.LayoutParams(d(4),d(42)).apply{rightMargin=d(11)})
''',
'''    head.addView(View(this).apply{background=android.graphics.drawable.GradientDrawable().apply{setColor(fg);cornerRadius=d(3).toFloat()}},LinearLayout.LayoutParams(d(4),d(34)).apply{rightMargin=d(9)})
''', "compact subject accent")
patch(dash,
'''    identity.addView(TextView(this@RovexSectionDashboardActivity).apply{text=label;textSize=16.5f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END})
    identity.addView(TextView(this@RovexSectionDashboardActivity).apply{text=allItems.size.toString()+" QBanks";textSize=9.5f;setTextColor(ThemeManager.muted(this@RovexSectionDashboardActivity));setPadding(0,d(3),0,0)})
''',
'''    identity.addView(TextView(this@RovexSectionDashboardActivity).apply{text=label;textSize=15.5f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END})
    identity.addView(TextView(this@RovexSectionDashboardActivity).apply{text=allItems.size.toString()+" QBanks";textSize=10f;setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));alpha=0.82f;setPadding(0,d(1),0,0)})
''', "subject identity contrast")
patch(dash,
'''    head.addView(TextView(this).apply{text=mastery.toString()+"%";textSize=13f;setTypeface(null,Typeface.BOLD);gravity=Gravity.CENTER;setTextColor(fg);background=android.graphics.drawable.GradientDrawable().apply{setColor(if(ThemeManager.isDark(this@RovexSectionDashboardActivity))0x20FFFFFF else 0x12000000);cornerRadius=d(12).toFloat()};setPadding(d(8),0,d(8),0)},LinearLayout.LayoutParams(d(58),d(34)).apply{leftMargin=d(8)})
''',
'''    head.addView(TextView(this).apply{text=mastery.toString()+"%";textSize=13f;setTypeface(null,Typeface.BOLD);gravity=Gravity.CENTER;setTextColor(fg);background=android.graphics.drawable.GradientDrawable().apply{setColor(if(ThemeManager.isDark(this@RovexSectionDashboardActivity))0x34FFFFFF else 0x1C000000);setStroke(d(1),fg);cornerRadius=d(11).toFloat()};setPadding(d(7),0,d(7),0);contentDescription=mastery.toString()+"% subject coverage"},LinearLayout.LayoutParams(d(58),d(32)).apply{leftMargin=d(6)})
''', "progress badge contrast")
patch(dash,
'''    val metrics=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL;setPadding(d(15),d(10),0,0)}
    fun metric(k:String,v:String){val m=LinearLayout(this@RovexSectionDashboardActivity).apply{orientation=LinearLayout.VERTICAL;setPadding(d(8),d(6),d(8),d(6));background=android.graphics.drawable.GradientDrawable().apply{setColor(if(ThemeManager.isDark(this@RovexSectionDashboardActivity))0x18FFFFFF else 0x0F000000);cornerRadius=d(10).toFloat()}};m.addView(TextView(this@RovexSectionDashboardActivity).apply{text=v;textSize=12f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity))});m.addView(TextView(this@RovexSectionDashboardActivity).apply{text=k;textSize=7.5f;setTextColor(ThemeManager.muted(this@RovexSectionDashboardActivity))});metrics.addView(m,LinearLayout.LayoutParams(0,d(42),1f).apply{rightMargin=d(5)})}
    metric("QUESTIONS",total.toString());metric("SOLVED",solved.toString());metric("ACCURACY",accuracy.toString()+"%")
    shell.addView(metrics)
    shell.addView(ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal).apply{max=100;progress=mastery;progressTintList=android.content.res.ColorStateList.valueOf(fg)},LinearLayout.LayoutParams(-1,d(5)).apply{topMargin=d(10);leftMargin=d(15);rightMargin=d(3)})
''',
'''    val metrics=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL;gravity=Gravity.CENTER_VERTICAL;setPadding(d(13),d(7),0,0)}
    fun metric(k:String,v:String){
        val item=LinearLayout(this@RovexSectionDashboardActivity).apply{orientation=LinearLayout.VERTICAL;gravity=Gravity.CENTER_VERTICAL;setPadding(d(7),d(3),d(7),d(3))}
        item.addView(TextView(this@RovexSectionDashboardActivity).apply{text=v;textSize=12f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity))})
        item.addView(TextView(this@RovexSectionDashboardActivity).apply{text=k;textSize=8.5f;setTypeface(null,Typeface.BOLD);setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));alpha=0.82f})
        metrics.addView(item,LinearLayout.LayoutParams(0,d(34),1f))
    }
    metric("QUESTIONS",total.toString());metric("SOLVED",solved.toString());metric("ACCURACY",accuracy.toString()+"%")
    shell.addView(metrics)
    shell.addView(ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal).apply{max=100;progress=mastery;progressTintList=android.content.res.ColorStateList.valueOf(fg)},LinearLayout.LayoutParams(-1,d(4)).apply{topMargin=d(5);leftMargin=d(13);rightMargin=d(2)})
''', "compact high-contrast QBank metrics")
patch(dash,
'''    renderTargetOrContent().addView(shell,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(8)})
''',
'''    renderTargetOrContent().addView(shell,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(6)})
''', "compact subject spacing")

test = '''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexFrankensteinImeAndQBankDensityRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }
    @Test fun frankensteinEditorHasRealMultilineHeightAndImeResize() {
        val ren = source("java/com/localqbank/library/RenActivity.kt")
        val manifest = source("AndroidManifest.xml")
        assertTrue(ren.contains("minLines=2; maxLines=4"))
        assertTrue(ren.contains("input.minHeight = dp(58)"))
        assertTrue(ren.contains("LinearLayout.LayoutParams(-1,-2)"))
        assertTrue(ren.contains("WindowInsetsCompat.Type.ime()"))
        assertTrue(manifest.contains("android:windowSoftInputMode=\\\"adjustResize\\\""))
    }
    @Test fun qbankSubjectMetricsStayCompleteButUseCompactReadableRail() {
        val dashboard = source("java/com/localqbank/library/RovexSectionDashboardActivity.kt")
        assertTrue(dashboard.contains("metric(\\\"QUESTIONS\\\",total.toString())"))
        assertTrue(dashboard.contains("metric(\\\"SOLVED\\\",solved.toString())"))
        assertTrue(dashboard.contains("metric(\\\"ACCURACY\\\",accuracy.toString()+\\\"%\\\")"))
        assertTrue(dashboard.contains("textSize=8.5f;setTypeface(null,Typeface.BOLD)"))
        assertTrue(dashboard.contains("setTextColor(ThemeManager.text(this@RovexSectionDashboardActivity));alpha=0.82f"))
        val card = dashboard.substringAfter("private fun subjectCategoryBox(").substringBefore("private fun unassignedCollectionBox(")
        assertFalse(card.contains("textSize=7.5f;setTextColor(ThemeManager.muted(this@RovexSectionDashboardActivity))"))
        assertTrue(dashboard.contains("canonicalSubjects.forEachIndexed{i,subject->subjectCategoryBox(subject,rowsForSubject(rows,subject),i)}"))
    }
}
'''
test_path = root / "app/src/test/java/com/localqbank/library/RovexFrankensteinImeAndQBankDensityRegressionTest.kt"
test_path.parent.mkdir(parents=True, exist_ok=True)
test_path.write_text(test)

for gradle in root.glob("app/build.gradle*"):
    source = gradle.read_text()
    if 'versionCode = 805' in source and 'versionName = "8.3.719"' in source:
        gradle.write_text(source.replace("versionCode = 805", "versionCode = 806", 1).replace('versionName = "8.3.719"', 'versionName = "8.3.720"', 1))
        break
else:
    raise SystemExit("Expected v8.3.719/versionCode 805 declaration was not found")
print("PASS: Phase 6 UI repair overlay applied (v8.3.720 / 806)")
