from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-rubika-pro-4.3.4.py <decoded-apk-directory>")

base = Path(sys.argv[1]).resolve()
if not base.is_dir():
    raise SystemExit(f"APK decode directory not found: {base}")


def require_file(relative_path):
    path = base / relative_path
    if not path.is_file():
        raise RuntimeError(f"Required file missing: {relative_path}")
    return path


def method_block(content, signature, label):
    start = content.find(signature)
    if start < 0:
        raise RuntimeError(f"Method not found: {label}")
    end = content.find(".end method", start)
    if end < 0:
        raise RuntimeError(f"Method is incomplete: {label}")
    return start, end + len(".end method"), content[start:end + len(".end method")]


def inject_touch_hook(path, signature, min_locals, label):
    source = path.read_text(encoding="utf-8")
    start, end, block = method_block(source, signature, label)
    if "LatifiLongPress;->onTouch" in block:
        return
    match = re.search(r"(?m)^(\s*)\.locals\s+(\d+)\s*$", block)
    if not match:
        raise RuntimeError(f"Register declaration not found: {label}")
    if int(match.group(2)) < min_locals:
        block = block[:match.start()] + f"{match.group(1)}.locals {min_locals}" + block[match.end():]
    match = re.search(r"(?m)^\s*\.locals\s+\d+\s*$", block)
    hook = (
        "\n\n    move-object/from16 v0, p1\n"
        "    move-object/from16 v1, p2\n"
        "    invoke-static {v0, v1}, Lorg/rbmain/ui/LatifiLongPress;->onTouch(Landroidx/recyclerview/widget/RecyclerView;Landroid/view/MotionEvent;)V\n"
    )
    block = block[:match.end()] + hook + block[match.end():]
    path.write_text(source[:start] + block + source[end:], encoding="utf-8")


metadata = require_file("apktool.yml")
meta = metadata.read_text(encoding="utf-8")
meta, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 434", meta)
meta, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.4", meta)
if code_count != 1 or name_count != 1:
    raise RuntimeError("Unexpected APK version metadata layout")
metadata.write_text(meta, encoding="utf-8")

dialogs_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity.smali")
dialogs = dialogs_path.read_text(encoding="utf-8")
legacy_pairs = [
    (
        "invoke-static {v0, v1}, Lorg/rbmain/ui/LatifiLocalColors;->setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
        "invoke-virtual {v0, v1}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    ),
    (
        "invoke-static {v0, v2}, Lorg/rbmain/ui/LatifiLocalColors;->setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
        "invoke-virtual {v0, v2}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    ),
]
for old, new in legacy_pairs:
    if old in dialogs:
        dialogs = dialogs.replace(old, new, 1)
if "setTenSecondLongClick" in dialogs:
    raise RuntimeError("Legacy long-click timeout override is still present")
if "->setOnItemClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemClickListenerExtended;)V" not in dialogs:
    raise RuntimeError("Native single-tap listener is missing")
if dialogs.count("->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V") < 2:
    raise RuntimeError("Native long-click listener registrations are missing")
dialogs_path.write_text(dialogs, encoding="utf-8")

for relative_path in [
    "smali_classes5/org/rbmain/ui/DialogsActivity$11.smali",
    "smali_classes5/org/rbmain/ui/DialogsActivity$51.smali",
]:
    callback = require_file(relative_path).read_text(encoding="utf-8")
    if "access$20800" not in callback:
        raise RuntimeError(f"Original chat preview callback is missing: {relative_path}")
    if "LatifiLongPress;->ignoreNativeChatLongPress" in callback:
        raise RuntimeError(f"A native preview interception was found: {relative_path}")

# Touch tracking is deliberately disabled in 4.3.4 until it can be attached without intercepting RecyclerView's normal tap dispatch.

colors_path = require_file("smali_classes5/org/rbmain/ui/LatifiLocalColors.smali")
colors = colors_path.read_text(encoding="utf-8")
if "show(Landroid/content/Context;Ljava/util/ArrayList;)V" not in colors:
    raise RuntimeError("Local color picker entry point is missing")
if "setTenSecondLongClick" in colors:
    start = colors.find(".method public static setTenSecondLongClick(")
    if start >= 0:
        end = colors.find(".end method", start)
        if end < 0:
            raise RuntimeError("Legacy timeout helper is incomplete")
        colors = colors[:start] + colors[end + len(".end method"):]
        colors_path.write_text(colors, encoding="utf-8")

cell_path = require_file("smali_classes4/org/rbmain/ui/Cells/DialogCell.smali")
cell = cell_path.read_text(encoding="utf-8")
if "getDialogId()J" not in cell:
    raise RuntimeError("DialogCell dialog ID accessor is missing")


print("Prepared Rubika-Pro 4.3.4: native RecyclerView tap dispatch is left completely untouched; local color picker source is preserved.")
