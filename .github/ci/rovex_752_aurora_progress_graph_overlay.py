#!/usr/bin/env python3
"""Replace the retro numbered Home chart with a luminous aurora accuracy trace."""
from pathlib import Path
import sys
GRAPH=Path("app/src/main/java/com/localqbank/library/TodayProgressGraphView.kt")
GRADLE=Path("app/build.gradle.kts")
PHASE=Path("app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt")
VISUAL=Path("app/src/test/java/com/localqbank/library/RovexHomeVisualRepairContractTest.kt")
DRAW=r'''    override fun onDraw(c: Canvas) {
        super.onDraw(c)
        val d=resources.displayMetrics.density
        val accent=ThemeManager.accent(context)
        val accent2=ThemeManager.accentSecondary(context)
        val coral=0xFFFF6B91.toInt()
        val left=13f*d
        val right=max(left+1f,width-13f*d)
        val top=10f*d
        val bottom=max(top+1f,height-12f*d)

        // Axis-free orbital track: short ticks retain temporal rhythm without retro grid lines.
        grid.strokeWidth=1.1f*d
        grid.color=accent2 and 0x24FFFFFF
        val trackY=bottom-2.5f*d
        c.drawLine(left,trackY,right,trackY,grid)
        for(i in 0..10) {
            val x=left+(right-left)*i/10f
            grid.alpha=if(i==0 || i==10) 110 else 54
            grid.strokeWidth=if(i%5==0) 2f*d else 1.2f*d
            c.drawLine(x,trackY-2.5f*d,x,trackY+2.5f*d,grid)
        }
        grid.alpha=255

        if(points.isEmpty()) {
            val y=top+(bottom-top)*.54f
            val empty=Path().apply {
                moveTo(left,y+3f*d)
                cubicTo(left+(right-left)*.25f,y-7f*d,left+(right-left)*.68f,y+7f*d,right,y-2f*d)
            }
            glow.color=accent2 and 0x44FFFFFF
            glow.strokeWidth=8f*d
            c.drawPath(empty,glow)
            line.color=0xBFFFFFFF.toInt()
            line.strokeWidth=2f*d
            c.drawPath(empty,line)
            label.textSize=10f*d
            label.color=ThemeManager.muted(context)
            label.textAlign=Paint.Align.CENTER
            c.drawText("YOUR ACCURACY TRACE WILL APPEAR HERE",width/2f,y+22f*d,label)
            return
        }

        // Bound path complexity on Home; the full source record list remains untouched.
        val displayPoints=if(points.size<=32) points else List(32) { index ->
            points[(index.toLong()*points.lastIndex/31L).toInt()]
        }
        val values=ArrayList<Pair<Float,Float>>(displayPoints.size)
        var correct=0
        val firstTime=displayPoints.first().at
        val lastTime=displayPoints.last().at
        val span=(lastTime-firstTime).coerceAtLeast(1L).toFloat()
        displayPoints.forEachIndexed { index,point ->
            if(point.correct) correct++
            val accuracy=correct*100f/(index+1)
            val timeX=((point.at-firstTime).toFloat()/span).coerceIn(0f,1f)
            val fallbackX=if(displayPoints.size<=1) .5f else index.toFloat()/(displayPoints.size-1)
            val horizontal=if(lastTime-firstTime<60_000L) fallbackX else timeX
            val x=left+(right-left)*horizontal
            val y=bottom-(bottom-top)*(.10f+.80f*(accuracy/100f).coerceIn(0f,1f))
            values+=x to y
        }
        val curve=Path().apply {
            moveTo(values.first().first,values.first().second)
            if(values.size==1) lineTo(values.first().first+.01f,values.first().second)
            else for(i in 1 until values.size) {
                val (x0,y0)=values[i-1]
                val (x1,y1)=values[i]
                val mid=(x0+x1)/2f
                cubicTo(mid,y0,mid,y1,x1,y1)
            }
        }
        val area=Path(curve).apply {
            lineTo(values.last().first,bottom-4f*d)
            lineTo(values.first().first,bottom-4f*d)
            close()
        }
        if(shaderWidth!=width || shaderHeight!=height || fillShader==null) {
            fillShader=LinearGradient(0f,top,0f,bottom,
                intArrayOf(accent2 and 0x3AFFFFFF,accent and 0x08FFFFFF,0x00FFFFFF),
                floatArrayOf(0f,.62f,1f),Shader.TileMode.CLAMP)
            shaderWidth=width
            shaderHeight=height
        }
        fill.shader=fillShader
        c.drawPath(area,fill)
        fill.shader=null

        // Preserve the luminous light-string: broad bloom, chromatic halo, bright filament.
        glow.color=accent2 and 0x4DFFFFFF
        glow.strokeWidth=9f*d
        glow.setShadowLayer(8f*d,0f,0f,accent2 and 0x77000000)
        c.drawPath(curve,glow)
        glow.clearShadowLayer()
        line.shader=LinearGradient(left,top,right,bottom,
            intArrayOf(accent2,0xEFFFFFFF.toInt(),accent,coral),
            floatArrayOf(0f,.34f,.72f,1f),Shader.TileMode.CLAMP)
        line.strokeWidth=3.2f*d
        line.setShadowLayer(5f*d,0f,0f,accent2 and 0x99000000)
        c.drawPath(curve,line)
        line.clearShadowLayer()
        line.shader=null
        line.color=0xF5FFFFFF.toInt()
        line.strokeWidth=1.15f*d
        c.drawPath(curve,line)

        if(shimmerAnimator?.isStarted==true && AnimationPolicy.enabled(context) && RovexLiveMotionSettings.enabled(context)) {
            val measure=PathMeasure(curve,false)
            val length=measure.length
            if(length>1f) {
                val center=length*shimmerPhase
                val half=(length*.095f).coerceAtLeast(9f*d)
                val segment=Path()
                if(measure.getSegment((center-half).coerceAtLeast(0f),(center+half).coerceAtMost(length),segment,true)) {
                    shimmer.color=0xFFFFFFFF.toInt()
                    shimmer.strokeWidth=2.4f*d
                    shimmer.setShadowLayer(6f*d,0f,0f,accent)
                    c.drawPath(segment,shimmer)
                    shimmer.clearShadowLayer()
                }
            }
        }

        // Correct answers glow teal; wrong answers stay coral. Markers remain event-bound.
        val stride=(values.size/7).coerceAtLeast(1)
        values.forEachIndexed { index,pair ->
            if(index!=values.lastIndex && index%stride!=0) return@forEachIndexed
            dot.color=if(displayPoints[index].correct) accent2 else coral
            dot.alpha=58
            c.drawCircle(pair.first,pair.second,5.2f*d,dot)
            dot.alpha=255
            c.drawCircle(pair.first,pair.second,if(index==values.lastIndex) 3.1f*d else 2.2f*d,dot)
        }
        val end=values.last()
        dot.color=accent2
        dot.alpha=65
        c.drawCircle(end.first,end.second,9f*d,dot)
        dot.alpha=255
        c.drawCircle(end.first,end.second,4.1f*d,dot)
        dot.color=0xFFFFFFFF.toInt()
        c.drawCircle(end.first,end.second,1.7f*d,dot)
    }
'''
def once(s,a,b,name):
    n=s.count(a)
    if n==0 and b in s:return s
    if n!=1:raise SystemExit(f"ROVEX_752_{name}_ANCHOR_COUNT_{n}")
    return s.replace(a,b,1)
def patch(root:Path):
    gp=root/GRAPH
    src=gp.read_text(encoding="utf-8")
    gradle=root/GRADLE
    current_gradle=gradle.read_text(encoding="utf-8")
    if ("YOUR ACCURACY TRACE WILL APPEAR HERE" in src
            and "versionCode = 827" in current_gradle
            and 'versionName = "8.3.741"' in current_gradle):
        print("PASS: aurora progress graph already applied; idempotent no-op")
        return
    start=src.find("    override fun onDraw(c: Canvas) {")
    if start<0:raise SystemExit("ROVEX_752_ONDRAW_START_MISSING")
    if not src.rstrip().endswith("}\n}"):raise SystemExit("ROVEX_752_GRAPH_FILE_SHAPE_CHANGED")
    end=src.rfind("\n}")
    gp.write_text(src[:start]+DRAW+src[end:],encoding="utf-8")
    gradle=root/GRADLE
    g=gradle.read_text(encoding="utf-8")
    g=once(g,"versionCode = 826","versionCode = 827","VERSION_CODE")
    g=once(g,'versionName = "8.3.740"','versionName = "8.3.741"',"VERSION_NAME")
    gradle.write_text(g,encoding="utf-8")
    phase=root/PHASE
    p=phase.read_text(encoding="utf-8")
    p=once(p,'versionCode = 826','versionCode = 827',"PHASE_VERSION_CODE")
    p=once(p,'versionName = \\"8.3.740\\"','versionName = \\"8.3.741\\"',"PHASE_VERSION_NAME")
    phase.write_text(p,encoding="utf-8")
    test=root/VISUAL
    t=test.read_text(encoding="utf-8")
    marker='    @Test fun qAndAHeaderMovesToolsIntoOverflowAndTruncatesTitle() {'
    method='''    @Test fun todayGraphUsesAuroraStringInsteadOfRetroNumberedAxes() {
        val graph=source("TodayProgressGraphView.kt")
        assertTrue(graph.contains("Bound path complexity on Home"))
        assertTrue(graph.contains("YOUR ACCURACY TRACE WILL APPEAR HERE"))
        assertTrue(graph.contains("glow.strokeWidth=9f*d"))
        assertTrue(graph.contains("line.strokeWidth=3.2f*d"))
        assertTrue(graph.contains("PathMeasure(curve,false)"))
        assertTrue(graph.contains("setTodayProgress(records"))
        assertFalse(graph.contains("drawText(\\\\\\"100\\\\\\""))
        assertFalse(graph.contains("drawText(\\\\\\"50\\\\\\""))
        assertFalse(graph.contains("for (i in 0..4)"))
        assertFalse(graph.contains("c.drawLine(left, y, right, y, grid)"))
    }

'''
    if "todayGraphUsesAuroraStringInsteadOfRetroNumberedAxes" not in t:
        if marker not in t:raise SystemExit("ROVEX_752_VISUAL_TEST_MARKER_MISSING")
        t=t.replace(marker,method+marker,1)
    test.write_text(t,encoding="utf-8")
    print("PASS: aurora progress graph applied; version 8.3.741 / code 827")
if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
