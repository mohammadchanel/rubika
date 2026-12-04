#!/usr/bin/env python3
from pathlib import Path
import sys


def replace_method(source: str, marker: str, replacement: str) -> str:
    start = source.find(marker)
    if start < 0:
        raise RuntimeError(f"Method not found: {marker}")
    end = source.find(".end method", start)
    if end < 0:
        raise RuntimeError(f"Method end not found: {marker}")
    end += len(".end method")
    return source[:start] + replacement.rstrip() + source[end:]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: fix-startup-tab-selection.py <decoded-apk-directory>")

    root = Path(sys.argv[1])
    yml = root / "apktool.yml"
    main_smali = root / "smali_classes3/ir/resaneh1/iptv/activity/MainTabFragment.smali"
    listener_smali = root / "smali_classes3/ir/resaneh1/iptv/activity/MainTabFragment$4.smali"

    for path in (yml, main_smali, listener_smali):
        if not path.is_file():
            raise RuntimeError(f"Required file missing: {path}")

    metadata = yml.read_text(encoding="utf-8")
    if metadata.count("  versionCode: 420") != 1 or metadata.count("  versionName: 4.2.0") != 1:
        raise RuntimeError("Unexpected apktool.yml version metadata; refusing to build")
    metadata = metadata.replace("  versionCode: 420", "  versionCode: 423", 1)
    metadata = metadata.replace("  versionName: 4.2.0", "  versionName: 4.2.3", 1)
    yml.write_text(metadata, encoding="utf-8")

    main = main_smali.read_text(encoding="utf-8")
    new_setup = ".method private setupViewPager()V\n" + """    .locals 6

    invoke-virtual {p0}, Lorg/rbmain/ui/ActionBar/BaseFragment;->getContext()Landroid/content/Context;
    move-result-object v0

    const/4 v2, 0x0

    :goto_0
    iget v3, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->tabCount:I
    if-ge v2, v3, :cond_0

    iget-object v3, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->totalTabTime:[J
    const-wide/16 v4, 0x0
    aput-wide v4, v3, v2

    iget-object v3, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->tabLayout:Lcom/google/android/material/tabs/TabLayout;
    invoke-virtual {v3}, Lcom/google/android/material/tabs/TabLayout;->newTab()Lcom/google/android/material/tabs/TabLayout$Tab;
    move-result-object v4

    const/4 v5, 0x0
    invoke-virtual {p0, v2, v5}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabView(IZ)Landroid/view/View;
    move-result-object v5

    invoke-virtual {v4, v5}, Lcom/google/android/material/tabs/TabLayout$Tab;->setCustomView(Landroid/view/View;)Lcom/google/android/material/tabs/TabLayout$Tab;
    move-result-object v4

    const/4 v5, 0x0
    invoke-virtual {v3, v4, v5}, Lcom/google/android/material/tabs/TabLayout;->addTab(Lcom/google/android/material/tabs/TabLayout$Tab;Z)V

    add-int/lit8 v2, v2, 0x1
    goto :goto_0

    :cond_0
    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->tabLayout:Lcom/google/android/material/tabs/TabLayout;
    invoke-static {v1}, Lorg/rbmain/ui/GhostSecUi;->tabs(Lcom/google/android/material/tabs/TabLayout;)V

    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->tabLayout:Lcom/google/android/material/tabs/TabLayout;
    new-instance v2, Lir/resaneh1/iptv/activity/MainTabFragment$4;
    invoke-direct {v2, p0, v0}, Lir/resaneh1/iptv/activity/MainTabFragment$4;-><init>(Lir/resaneh1/iptv/activity/MainTabFragment;Landroid/content/Context;)V
    invoke-virtual {v1, v2}, Lcom/google/android/material/tabs/TabLayout;->addOnTabSelectedListener(Lcom/google/android/material/tabs/TabLayout$OnTabSelectedListener;)V

    invoke-virtual {p0}, Lir/resaneh1/iptv/activity/MainTabFragment;->setChatTabNumber()V
    return-void
.end method"""

    main = replace_method(main, ".method private setupViewPager()V", new_setup)

    main = main.replace(
        "invoke-virtual {p0, p1, p2}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabText(I)Ljava/lang/String;",
        "invoke-virtual {p0, p1}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabText(I)Ljava/lang/String;",
        1,
    )
    main = main.replace(
        "invoke-virtual {p0, p2, p3}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabText(I)Ljava/lang/String;",
        "invoke-virtual {p0, p2}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabText(I)Ljava/lang/String;",
        1,
    )

    safe_status_bar = ".method public isLightStatusBar()Z\\n" + """    .locals 2

    invoke-virtual {p0}, Lir/resaneh1/iptv/activity/MainTabFragment;->getSelectedTabIndex()I
    move-result v0

    if-nez v0, :cond_0
    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->dialogActivity:Lorg/rbmain/ui/DialogsActivity;
    goto :check_fragment

    :cond_0
    const/4 v1, 0x1
    if-ne v0, v1, :cond_1
    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->contactFragment:Lorg/rbmain/ui/ContactsActivity;
    goto :check_fragment

    :cond_1
    const/4 v1, 0x2
    if-ne v0, v1, :cond_2
    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->settingFragment:Lorg/rbmain/ui/ProfileActivity;
    goto :check_fragment

    :cond_2
    const/4 v1, 0x3
    if-ne v0, v1, :fallback
    iget-object v1, p0, Lir/resaneh1/iptv/activity/MainTabFragment;->myProfileFragment:Lir/resaneh1/iptv/fragment/rubino/RubinoProfileActivity;

    :check_fragment
    if-eqz v1, :fallback
    invoke-virtual {v1}, Lorg/rbmain/ui/ActionBar/BaseFragment;->isLightStatusBar()Z
    move-result v0
    return v0

    :fallback
    invoke-super {p0}, Lorg/rbmain/ui/ActionBar/BaseFragment;->isLightStatusBar()Z
    move-result v0
    return v0
.end method"""

    main = replace_method(main, ".method public isLightStatusBar()Z", safe_status_bar)
    main_smali.write_text(main, encoding="utf-8")

    listener = listener_smali.read_text(encoding="utf-8")
    safe_reselect = ".method public onTabReselected(Lcom/google/android/material/tabs/TabLayout$Tab;)V\n" + """    .locals 2

    invoke-virtual {p1}, Lcom/google/android/material/tabs/TabLayout$Tab;->getPosition()I
    move-result v0
    if-nez v0, :cond_0

    iget-object v0, p0, Lir/resaneh1/iptv/activity/MainTabFragment$4;->this$0:Lir/resaneh1/iptv/activity/MainTabFragment;
    iget-object v0, v0, Lir/resaneh1/iptv/activity/MainTabFragment;->dialogActivity:Lorg/rbmain/ui/DialogsActivity;
    if-eqz v0, :cond_0

    const/4 v1, 0x0
    invoke-virtual {v0, v1, v1}, Lorg/rbmain/ui/DialogsActivity;->scrollToTop(ZZ)V

    :cond_0
    return-void
.end method"""
    listener = replace_method(listener, ".method public onTabReselected(Lcom/google/android/material/tabs/TabLayout$Tab;)V", safe_reselect)
    listener_smali.write_text(listener, encoding="utf-8")

    if "invoke-virtual {p0, p1, p2}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabText(I)Ljava/lang/String;" in main:
        raise RuntimeError("getTabView still calls getTabText with an invalid argument count")
    if "invoke-virtual {p0, p2, p3}, Lir/resaneh1/iptv/activity/MainTabFragment;->getTabText(I)Ljava/lang/String;" in main:
        raise RuntimeError("setTabView still calls getTabText with an invalid argument count")

    setup_start = main.find(".method private setupViewPager()V")
    setup_end = main.find(".end method", setup_start)
    setup = main[setup_start:setup_end]
    if "addTab(Lcom/google/android/material/tabs/TabLayout$Tab;Z)V" not in setup:
        raise RuntimeError("Tabs are still being auto-selected during setup")
    if "addTab(Lcom/google/android/material/tabs/TabLayout$Tab;)V" in setup:
        raise RuntimeError("An auto-selecting addTab call remains")

    print("Legendary startup fix applied: version 4.2.3 / code 423")
    print("Tabs are added without auto-selecting the first tab.")
    print("The initial tab selection now runs through onTabSelected after listener registration.")


if __name__ == "__main__":
    main()
