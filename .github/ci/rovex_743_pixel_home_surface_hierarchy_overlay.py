#!/usr/bin/env python3
"""Pixel Home surface hierarchy refinement; runs after the v8.3.736 Pixel overlay."""
from pathlib import Path
import sys
BASE = Path("app/src/main/java/com/localqbank/library")
def once(path, old, new, label):
    s=path.read_text(encoding="utf-8"); n=s.count(old)
    if n==0 and new in s: return
    if n!=1: raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {n}")
    path.write_text(s.replace(old,new,1),encoding="utf-8")
def patch(root):
    home=root/BASE/"RovexHomeRevolution.kt"
    once(home, """    private fun card(c:Context,index:Int=0):android.graphics.drawable.Drawable {
        return RovexVisualSurfaceStyle.glass(c,18f,true)
    }
""", """    /** Home-only hierarchy: Pixel uses layout/tonal contrast first, surfaces only when useful. */
    private fun homeInteractiveSurface(c:Context, radiusDp:Float, fill:Boolean=false):android.graphics.drawable.Drawable {
        if (ThemeManager.get(c) != ThemeManager.PIXEL) return RovexVisualSurfaceStyle.interactiveGlass(c,radiusDp,fill)
        val radius = d(radiusDp.toInt(),c).toFloat()
        val content = GradientDrawable().apply { cornerRadius=radius; setColor(if(fill) ThemeManager.elevated(c) else Color.TRANSPARENT) }
        val mask = GradientDrawable().apply { cornerRadius=radius; setColor(Color.WHITE) }
        return android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(Color.argb(if(ThemeManager.isDark(c))54 else 34,
                Color.red(ThemeManager.accent(c)),Color.green(ThemeManager.accent(c)),Color.blue(ThemeManager.accent(c)))), content, mask)
    }
    private fun card(c:Context,index:Int=0):android.graphics.drawable.Drawable {
        if (ThemeManager.get(c) == ThemeManager.PIXEL) {
            val roles=ThemeManager.colorRoles(c)
            return GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(roles.surfaceContainer,roles.surfaceElevated)).apply { cornerRadius=d(18,c).toFloat() }
        }
        return RovexVisualSurfaceStyle.glass(c,18f,true)
    }
""","Home surface policy")
    once(home, 'val box=FrameLayout(a).apply{background=RovexVisualSurfaceStyle.interactiveGlass(a,18f,true);setPadding(0,0,0,0);clipChildren=true;clipToPadding=true;isClickable=true;isFocusable=true;contentDescription="$title. $sub";elevation=d(3,a).toFloat();setOnClickListener{target()}}',
        'val box=FrameLayout(a).apply{background=homeInteractiveSurface(a,18f,false);setPadding(0,0,0,0);clipChildren=true;clipToPadding=true;isClickable=true;isFocusable=true;contentDescription="$title. $sub";elevation=if(ThemeManager.get(a)==ThemeManager.PIXEL) 0f else d(3,a).toFloat();setOnClickListener{target()}}',"feature tiles")
    once(home, """                setColor(RovexVisualColors.primaryContainer(a))
                setStroke(d(1,a), RovexVisualColors.border(a, true))
""","""                setColor(RovexVisualColors.primaryContainer(a))
                if (ThemeManager.get(a) != ThemeManager.PIXEL) setStroke(d(1,a), RovexVisualColors.border(a, true))
""","feature icon outline")
    once(home, """            background = RovexVisualSurfaceStyle.interactiveGlass(a, 18f, true)
            isClickable = true
""","""            background = homeInteractiveSurface(a, 18f, false)
            isClickable = true
""","QBank action surface")
    once(home, """                setColor(RovexVisualColors.primaryContainer(a))
                setStroke(d(1, a), RovexVisualColors.border(a, true))
""","""                setColor(RovexVisualColors.primaryContainer(a))
                if (ThemeManager.get(a) != ThemeManager.PIXEL) setStroke(d(1, a), RovexVisualColors.border(a, true))
""","QBank icon outline")
    once(home, """val search=tv(a,"⌕   Search questions, topics, anything…   ✦",14f,ThemeManager.text(a),false).apply{gravity=Gravity.CENTER_VERTICAL;tag="rovex_home_search";contentDescription="Search questions, topics and QBank content";setPadding(d(12,a),0,d(12,a),0);background=RovexVisualSurfaceStyle.interactiveGlass(a,18f,true);setOnClickListener{a.startActivity(Intent(a,SearchActivity::class.java).putExtra("focusSearch",true))}}""",
"""val search=tv(a,"⌕   Search questions, topics, anything…   ✦",14f,ThemeManager.text(a),false).apply{gravity=Gravity.CENTER_VERTICAL;tag="rovex_home_search";contentDescription="Search questions, topics and QBank content";setPadding(d(12,a),0,d(12,a),0);background=homeInteractiveSurface(a,24f,true);setOnClickListener{a.startActivity(Intent(a,SearchActivity::class.java).putExtra("focusSearch",true))}}""","search surface")
    once(home, "background=RovexVisualSurfaceStyle.interactiveGlass(a,18f,false);isClickable=true;setOnClickListener{a.startActivity(Intent(a,RovexOnlineActivity::class.java))}",
        "background=homeInteractiveSurface(a,18f,false);isClickable=true;setOnClickListener{a.startActivity(Intent(a,RovexOnlineActivity::class.java))}","online row")
    once(home, "setPadding(d(12,a),d(8,a),d(12,a),d(8,a));background=card(a,2)",
        "setPadding(d(4,a),d(8,a),d(4,a),d(8,a));background=if(ThemeManager.get(a)==ThemeManager.PIXEL) android.graphics.drawable.ColorDrawable(Color.TRANSPARENT) else card(a,2)","daily motivation unboxed")
    once(home, "background = RovexVisualSurfaceStyle.interactiveGlass(a,16f,true)",
        "background = homeInteractiveSurface(a,16f,false)","Continue Learning row")
    once(home, "orientation=LinearLayout.VERTICAL;setPadding(d(12,a),d(10,a),d(12,a),d(10,a));background=card(a,2);elevation=d(3,a).toFloat()",
        "orientation=LinearLayout.VERTICAL;setPadding(d(12,a),d(10,a),d(12,a),d(10,a));background=card(a,2);elevation=if(ThemeManager.get(a)==ThemeManager.PIXEL) 0f else d(3,a).toFloat()","progress panel depth")
    s=home.read_text(encoding="utf-8")
    required=["private fun homeInteractiveSurface","background=homeInteractiveSurface(a,18f,false)",
      "background=if(ThemeManager.get(a)==ThemeManager.PIXEL) android.graphics.drawable.ColorDrawable(Color.TRANSPARENT) else card(a,2)",
      "background = homeInteractiveSurface(a,16f,false)",
      "elevation=if(ThemeManager.get(a)==ThemeManager.PIXEL) 0f else d(3,a).toFloat()"]
    missing=[x for x in required if x not in s]
    if missing: raise SystemExit("FATAL Home surface hierarchy incomplete: "+repr(missing))
    print("PASS: Pixel Home open sections, restrained surfaces, shared ripple policy")
if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: script.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
