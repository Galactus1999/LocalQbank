#!/usr/bin/env python3
"""Regression checks for the v8.3.748 QBank selector and routing overlay."""
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[2]
OVERLAY=ROOT/".github/ci/rovex_760_qbank_exam_selector_overlay.py"
class QBankExamSelectorOverlayTest(unittest.TestCase):
    def test_overlay_is_present_and_fail_closed(self):
        self.assertTrue(OVERLAY.is_file())
        s=OVERLAY.read_text(encoding="utf-8")
        self.assertIn("versionCode = 833",s)
        self.assertIn("versionCode = 834",s)
        self.assertIn("versionCode = 835",s)
        self.assertIn("versionCode = 836",s)
        self.assertIn('versionName = "8.3.749"',s)
        self.assertIn('versionName = "8.3.750"',s)
        self.assertIn('applicationId = "com.localqbank.library"',s)
        self.assertIn("FATAL v8.3.748 baseline mismatch",s)
    def test_overlay_covers_compact_selectors_and_both_mbbs_tracks(self):
        s=OVERLAY.read_text(encoding="utf-8")
        for marker in ("showExamSelector()","showQuestionFilter()","showBrowseSelector()","metadataSegments",
                       "taxonomy.search(segment, 6)","neetPgAndIniCetSelectorsBothOpenSubjectAndTopicPathways",
                       "examAndQuestionNavigationUsesCompactPopupSelectors",
                       "composeAndNativeViewSurfacesShareThePixelTypefaceOwner",
                       "RovexThemeEngine.applyTypographyOnly(activity)",
                       "All eligible imported questions",
                       "includes unclassified tests; explicit other-exam markers are excluded",
                       "holder.root.tag = item.key",
                       "startsWith(\"group:\")",
                       "findViewHolderForAdapterPosition(position)",
                       "real specialty group pathway",
                       "assertFalse(activity.contains(\"ComposeView\"))"):
            self.assertIn(marker,s)
        self.assertNotIn("findViewHolderForAdapterPosition(1)",s)
if __name__=="__main__":unittest.main()
