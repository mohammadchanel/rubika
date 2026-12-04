#!/usr/bin/env python3
from pathlib import Path
import re
import sys

VERSION_NAME = "4.2.6"
VERSION_CODE = 426

MAIN_LAYOUT = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout android:id="@id/container" android:layout_width="match_parent" android:layout_height="match_parent"
  xmlns:android="http://schemas.android.com/apk/res/android" xmlns:app="http://schemas.android.com/apk/res-auto">
    <FrameLayout android:id="@id/fragmentContrainer" android:layout_width="match_parent" android:layout_height="match_parent" android:layout_marginBottom="70.0dp" />
    <View android:layout_gravity="bottom" android:id="@id/divider" android:background="#2b3a4b" android:layout_width="match_parent" android:layout_height="1.0dp" android:layout_marginBottom="70.0dp" />
    <ir.appp.ui.view.TabLayoutWrapper android:layout_gravity="bottom" android:id="@id/tabLayout" android:background="@drawable/legendary_bottom_bar" android:layout_width="match_parent" android:layout_height="64.0dp" android:layout_marginBottom="6.0dp" android:layout_marginStart="8.0dp" android:layout_marginEnd="8.0dp" android:paddingStart="4.0dp" android:paddingEnd="4.0dp" app:tabGravity="fill" app:tabIndicatorColor="@android:color/transparent" app:tabIndicatorHeight="0.0dp" app:tabMaxWidth="0.0dp" app:tabMode="fixed" app:tabPaddingEnd="0.0dp" app:tabPaddingStart="0.0dp" app:tabTextAppearance="@style/TabTextAppearance" />
</FrameLayout>
"""
CELL_LAYOUT = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout android:background="@drawable/legendary_tab_selector" android:layout_width="match_parent" android:layout_height="60.0dp"
  xmlns:android="http://schemas.android.com/apk/res/android">
    <LinearLayout android:gravity="center" android:orientation="vertical" android:background="@android:color/transparent" android:paddingTop="4.0dp" android:paddingBottom="2.0dp" android:layout_width="match_parent" android:layout_height="match_parent">
        <ImageView android:id="@id/imageView" android:layout_width="26.0dp" android:layout_height="25.0dp" android:src="@drawable/ic_chat_fill" android:scaleType="fitCenter" />
        <TextView android:textSize="10.0sp" android:ellipsize="end" android:gravity="center" android:id="@id/textView" android:layout_width="wrap_content" android:layout_height="wrap_content" android:layout_marginTop="3.0dp" android:text="گفتگوها" android:maxLines="1" style="@style/f11" />
    </LinearLayout>
    <TextView android:textSize="9.0sp" android:textColor="@android:color/white" android:gravity="center" android:layout_gravity="top|center_horizontal" android:id="@id/textViewNumber" android:background="@drawable/shape_red_background" android:visibility="gone" android:layout_width="wrap_content" android:layout_height="wrap_content" android:layout_marginTop="1.0dp" android:minWidth="18.0dp" android:minHeight="18.0dp" android:text="1" android:paddingStart="3.0dp" android:paddingEnd="3.0dp" android:layout_marginStart="18.0dp" />
</FrameLayout>
"""
BOTTOM = """<?xml version="1.0" encoding="utf-8"?>
<shape android:shape="rectangle" xmlns:android="http://schemas.android.com/apk/res/android">
    <solid android:color="#17212b" />
    <corners android:radius="24.0dp" />
    <stroke android:width="1.0dp" android:color="#2a3b4e" />
</shape>
"""
SELECTOR = """<?xml version="1.0" encoding="utf-8"?>
<selector xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:state_selected="true">
        <shape android:shape="rectangle"><solid android:color="#274d73" /><corners android:radius="20.0dp" /></shape>
    </item>
    <item><shape android:shape="rectangle"><solid android:color="#0017212b" /><corners android:radius="20.0dp" /></shape></item>
</selector>
"""

def replace_method(src, marker, transform):
    a = src.find(marker)
    if a < 0:
        raise RuntimeError(f"Missing method: {marker}")
    b = src.find(".end method", a)
    if b < 0:
        raise RuntimeError(f"Missing method end: {marker}")
    b += len(".end method")
    return src[:a] + transform(src[a:b]) + src[b:]

def colorize(method, reg, selected):
    key = "key_profile_tabSelectedText" if selected else "key_profile_tabText"
    color = "-0x9d4809" if selected else "-0xe0a07"
    pat = rf"    sget {reg}, Lorg/rbmain/ui/ActionBar/Theme;->{key}:I\n\s*invoke-static \{{{reg}\}}, Lorg/rbmain/ui/ActionBar/Theme;->getColor\(I\)I\n\s*move-result {reg}"
    out, n = re.subn(pat, f"    const {reg}, {color}", method)
    if n != 1:
        raise RuntimeError(f"Expected one {key} color block, found {n}")
    return out

def once(src, old, new, label):
    n = src.count(old)
    if n != 1:
        raise RuntimeError(f"Expected one {label}, found {n}")
    return src.replace(old, new, 1)

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: prepare-legendary-4.2.6.py <decoded-apk-directory>")
    root = Path(sys.argv[1])
    yml = root / "apktool.yml"
    mainfile = root / "smali_classes3/ir/resaneh1/iptv/activity/MainTabFragment.smali"
    listenerfile = root / "smali_classes3/ir/resaneh1/iptv/activity/MainTabFragment$4.smali"
    for p in (yml, mainfile, listenerfile, root / "res/layout/main_tab_fragment.xml", root / "res/layout/cell_tab.xml"):
        if not p.is_file():
            raise RuntimeError(f"Required original APK file missing: {p}")

    y = yml.read_text(encoding="utf-8")
    y, n1 = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", rf"\g<1> {VERSION_CODE}", y)
    y, n2 = re.subn(r"(?m)^(\s+versionName:)\s*.*$", rf"\g<1> {VERSION_NAME}", y)
    if n1 != 1 or n2 != 1:
        raise RuntimeError("Unexpected apktool version metadata")
    yml.write_text(y, encoding="utf-8")

    smali = mainfile.read_text(encoding="utf-8")
    for x in ("HomeVodFragment", "RubinoPostGridActivity", "NewRubinoPostListActivity",
              "DialogsActivity", "HomePageActivityNew", "selectRubino()V",
              "selectExploreTab(", "selectChatTab()V", "selectVodTab()V", "selectServiceTabNew(Z)V"):
        if x not in smali:
            raise RuntimeError(f"Original navigation symbol missing: {x}")
    if "myProfileFragment" in smali:
        raise RuntimeError("Replacement profile fragment detected")

    def setup(m):
        old = (
            "    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->tabLayout:Lcom/google/android/material/tabs/TabLayout;\n\n"
            "    sget v2, Lorg/rbmain/ui/ActionBar/Theme;->key_windowBackgroundWhite:I\n\n"
            "    invoke-static {v2}, Lorg/rbmain/ui/ActionBar/Theme;->getColor(I)I\n\n"
            "    move-result v2\n\n"
            "    invoke-virtual {v1, v2}, Landroid/view/View;->setBackgroundColor(I)V"
        )
        return once(m, old, "", "theme background override")
    smali = replace_method(smali, ".method private setupViewPager()V", setup)
    smali = replace_method(smali, ".method public getTabView(IZ)Landroid/view/View;",
                           lambda m: colorize(colorize(m, "v2", True), "v2", False))
    smali = replace_method(smali, ".method public setTabView(Landroid/view/View;IZ)Landroid/view/View;",
                           lambda m: colorize(colorize(m, "v1", True), "v1", False))

    for x in (".method public getCurrentFragment()", ".method public onBackPressed()Z",
              ".method private getDialogActivity()", ".method public getRubinoFragment()",
              ".method private getExploreFragment(", ".method private getServiceFragmentNew()"):
        if x not in smali:
            raise RuntimeError(f"Original navigation method missing: {x}")
    mainfile.write_text(smali, encoding="utf-8")

    listener = listenerfile.read_text(encoding="utf-8")
    if "onTabSelected" not in listener or "onTabReselected" not in listener or "getMyProfileFragment" in listener:
        raise RuntimeError("Original tab listener missing or modified")

    (root / "res/layout/main_tab_fragment.xml").write_text(MAIN_LAYOUT, encoding="utf-8")
    (root / "res/layout/cell_tab.xml").write_text(CELL_LAYOUT, encoding="utf-8")
    dr = root / "res/drawable"
    dr.mkdir(parents=True, exist_ok=True)
    (dr / "legendary_bottom_bar.xml").write_text(BOTTOM, encoding="utf-8")
    (dr / "legendary_tab_selector.xml").write_text(SELECTOR, encoding="utf-8")
    print("Prepared Legendary 4.2.6 / 426")
    print("Original five destinations retained: VOD, Explore, Rubino, Messenger, Services")
    print("Original fragments, navigation, listener and unread-badge behavior retained")

if __name__ == "__main__":
    main()
