from pathlib import Path
import re
import sys

base = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if base is None or not base.is_dir():
    raise SystemExit("Usage: prepare-rubika-pro-4.3.1.py <decoded-apk-directory>")


def require_file(relative_path):
    path = base / relative_path
    if not path.is_file():
        raise RuntimeError(f"Required file missing: {path}")
    return path


def replace_once(content, old, new, label):
    count = content.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label}, found {count}")
    return content.replace(old, new, 1)


metadata = require_file("apktool.yml")
content = metadata.read_text(encoding="utf-8")
content, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 431", content)
content, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.1", content)
if code_count != 1 or name_count != 1:
    raise RuntimeError("Unexpected APK version metadata")
metadata.write_text(content, encoding="utf-8")

colors = require_file("smali_classes5/org/rbmain/ui/LatifiLocalColors.smali")
content = colors.read_text(encoding="utf-8")
helper = r""".method public static setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V
    .locals 2

    const-wide/16 v0, 0x2710

    invoke-virtual {p0, p1, v0, v1}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;J)V

    return-void
.end method

"""
if "setTenSecondLongClick" in content:
    raise RuntimeError("Ten-second long-click helper already exists")
content = replace_once(content, ".method public static getColor(Landroid/content/Context;JII)I", helper + ".method public static getColor(Landroid/content/Context;JII)I", "ten-second long-press helper insertion")
colors.write_text(content, encoding="utf-8")

dialogs = require_file("smali_classes5/org/rbmain/ui/DialogsActivity.smali")
content = dialogs.read_text(encoding="utf-8")
content = replace_once(
    content,
    "invoke-virtual {v0, v2}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    "invoke-static {v0, v2}, Lorg/rbmain/ui/LatifiLocalColors;->setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    "main dialog ten-second long-click registration"
)
content = replace_once(
    content,
    "invoke-virtual {v0, v1}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    "invoke-static {v0, v1}, Lorg/rbmain/ui/LatifiLocalColors;->setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    "search dialog ten-second long-click registration"
)
if "setOnItemClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemClickListenerExtended;)V" not in content:
    raise RuntimeError("Original short-tap click listener was not preserved")
dialogs.write_text(content, encoding="utf-8")

print("Prepared Rubika-Pro 4.3.1: tap opens chat; a 10-second hold opens the original action menu with local color controls")
