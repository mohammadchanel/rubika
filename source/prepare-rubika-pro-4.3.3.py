from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-rubika-pro-4.3.3.py <decoded-apk-directory>")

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
meta, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 433", meta)
meta, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.3", meta)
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

listener_path = require_file(
    "smali_classes4/org/rbmain/ui/Components/RecyclerListView$RecyclerListViewItemClickListener.smali"
)
inject_touch_hook(
    listener_path,
    ".method public onInterceptTouchEvent(Landroidx/recyclerview/widget/RecyclerView;Landroid/view/MotionEvent;)Z",
    2,
    "RecyclerListView touch intercept",
)
inject_touch_hook(
    listener_path,
    ".method public onTouchEvent(Landroidx/recyclerview/widget/RecyclerView;Landroid/view/MotionEvent;)V",
    2,
    "RecyclerListView touch event",
)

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

helper_path = base / "smali_classes5/org/rbmain/ui/LatifiLongPress.smali"
runnable_path = base / "smali_classes5/org/rbmain/ui/LatifiLongPress$1.smali"
if helper_path.exists() or runnable_path.exists():
    raise RuntimeError("LatifiLongPress helper already exists; use a clean decoded base APK")

helper = r""".class public final Lorg/rbmain/ui/LatifiLongPress;
.super Ljava/lang/Object;

.field private static final handler:Landroid/os/Handler;
.field private static active:Z
.field private static context:Landroid/content/Context;
.field private static dialogId:J
.field private static downX:F
.field private static downY:F
.field private static cell:Lorg/rbmain/ui/Cells/DialogCell;
.field private static pending:Ljava/lang/Runnable;
.field private static touchSlop:F

.method static constructor <clinit>()V
    .locals 2
    invoke-static {}, Landroid/os/Looper;->getMainLooper()Landroid/os/Looper;
    move-result-object v0
    new-instance v1, Landroid/os/Handler;
    invoke-direct {v1, v0}, Landroid/os/Handler;-><init>(Landroid/os/Looper;)V
    sput-object v1, Lorg/rbmain/ui/LatifiLongPress;->handler:Landroid/os/Handler;
    return-void
.end method

.method public static onTouch(Landroidx/recyclerview/widget/RecyclerView;Landroid/view/MotionEvent;)V
    .locals 8
    if-eqz p0, :latifi_touch_done
    if-eqz p1, :latifi_touch_done
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getActionMasked()I
    move-result v0
    if-nez v0, :latifi_touch_move
    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getX()F
    move-result v1
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getY()F
    move-result v2
    invoke-virtual {p0, v1, v2}, Landroidx/recyclerview/widget/RecyclerView;->findChildViewUnder(FF)Landroid/view/View;
    move-result-object v3
    instance-of v4, v3, Lorg/rbmain/ui/Cells/DialogCell;
    if-eqz v4, :latifi_touch_done
    check-cast v3, Lorg/rbmain/ui/Cells/DialogCell;
    invoke-virtual {v3}, Lorg/rbmain/ui/Cells/DialogCell;->getDialogId()J
    move-result-wide v4
    const-wide/16 v6, 0x0
    cmp-long v6, v4, v6
    if-eqz v6, :latifi_touch_done
    sput-object v3, Lorg/rbmain/ui/LatifiLongPress;->cell:Lorg/rbmain/ui/Cells/DialogCell;
    sput-wide v4, Lorg/rbmain/ui/LatifiLongPress;->dialogId:J
    invoke-virtual {v3}, Landroid/view/View;->getContext()Landroid/content/Context;
    move-result-object v4
    sput-object v4, Lorg/rbmain/ui/LatifiLongPress;->context:Landroid/content/Context;
    sput v1, Lorg/rbmain/ui/LatifiLongPress;->downX:F
    sput v2, Lorg/rbmain/ui/LatifiLongPress;->downY:F
    invoke-static {v4}, Landroid/view/ViewConfiguration;->get(Landroid/content/Context;)Landroid/view/ViewConfiguration;
    move-result-object v5
    invoke-virtual {v5}, Landroid/view/ViewConfiguration;->getScaledTouchSlop()I
    move-result v5
    int-to-float v5, v5
    sput v5, Lorg/rbmain/ui/LatifiLongPress;->touchSlop:F
    const/4 v5, 0x1
    sput-boolean v5, Lorg/rbmain/ui/LatifiLongPress;->active:Z
    new-instance v5, Lorg/rbmain/ui/LatifiLongPress$1;
    invoke-direct {v5}, Lorg/rbmain/ui/LatifiLongPress$1;-><init>()V
    sput-object v5, Lorg/rbmain/ui/LatifiLongPress;->pending:Ljava/lang/Runnable;
    sget-object v4, Lorg/rbmain/ui/LatifiLongPress;->handler:Landroid/os/Handler;
    const-wide/16 v6, 0x2710
    invoke-virtual {v4, v5, v6, v7}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z
    goto :latifi_touch_done
    :latifi_touch_move
    const/4 v1, 0x1
    if-eq v0, v1, :latifi_touch_end
    const/4 v1, 0x3
    if-eq v0, v1, :latifi_touch_end
    const/4 v1, 0x2
    if-ne v0, v1, :latifi_touch_done
    sget-boolean v1, Lorg/rbmain/ui/LatifiLongPress;->active:Z
    if-eqz v1, :latifi_touch_done
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getX()F
    move-result v1
    sget v2, Lorg/rbmain/ui/LatifiLongPress;->downX:F
    sub-float/2addr v1, v2
    invoke-static {v1}, Ljava/lang/Math;->abs(F)F
    move-result v1
    invoke-virtual {p1}, Landroid/view/MotionEvent;->getY()F
    move-result v2
    sget v3, Lorg/rbmain/ui/LatifiLongPress;->downY:F
    sub-float/2addr v2, v3
    invoke-static {v2}, Ljava/lang/Math;->abs(F)F
    move-result v2
    sget v3, Lorg/rbmain/ui/LatifiLongPress;->touchSlop:F
    cmpl-float v4, v1, v3
    if-lez v4, :latifi_check_vertical
    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V
    goto :latifi_touch_done
    :latifi_check_vertical
    cmpl-float v4, v2, v3
    if-lez v4, :latifi_touch_done
    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V
    goto :latifi_touch_done
    :latifi_touch_end
    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V
    :latifi_touch_done
    return-void
.end method

.method private static cancelPending()V
    .locals 2
    sget-object v0, Lorg/rbmain/ui/LatifiLongPress;->pending:Ljava/lang/Runnable;
    if-eqz v0, :latifi_clear
    sget-object v1, Lorg/rbmain/ui/LatifiLongPress;->handler:Landroid/os/Handler;
    invoke-virtual {v1, v0}, Landroid/os/Handler;->removeCallbacks(Ljava/lang/Runnable;)V
    :latifi_clear
    const/4 v0, 0x0
    sput-object v0, Lorg/rbmain/ui/LatifiLongPress;->pending:Ljava/lang/Runnable;
    sput-object v0, Lorg/rbmain/ui/LatifiLongPress;->context:Landroid/content/Context;
    sput-object v0, Lorg/rbmain/ui/LatifiLongPress;->cell:Lorg/rbmain/ui/Cells/DialogCell;
    const-wide/16 v0, 0x0
    sput-wide v0, Lorg/rbmain/ui/LatifiLongPress;->dialogId:J
    const/4 v0, 0x0
    sput-boolean v0, Lorg/rbmain/ui/LatifiLongPress;->active:Z
    return-void
.end method

.method public static fire()V
    .locals 6
    sget-boolean v0, Lorg/rbmain/ui/LatifiLongPress;->active:Z
    if-eqz v0, :latifi_fire_done
    sget-object v0, Lorg/rbmain/ui/LatifiLongPress;->cell:Lorg/rbmain/ui/Cells/DialogCell;
    if-eqz v0, :latifi_fire_done
    invoke-virtual {v0}, Lorg/rbmain/ui/Cells/DialogCell;->getDialogId()J
    move-result-wide v1
    sget-wide v3, Lorg/rbmain/ui/LatifiLongPress;->dialogId:J
    cmp-long v1, v1, v3
    if-nez v1, :latifi_fire_done
    sget-object v1, Lorg/rbmain/ui/LatifiLongPress;->context:Landroid/content/Context;
    if-eqz v1, :latifi_fire_done
    new-instance v2, Ljava/util/ArrayList;
    invoke-direct {v2}, Ljava/util/ArrayList;-><init>()V
    invoke-static {v3, v4}, Ljava/lang/Long;->valueOf(J)Ljava/lang/Long;
    move-result-object v3
    invoke-virtual {v2, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    invoke-static {v1, v2}, Lorg/rbmain/ui/LatifiLocalColors;->show(Landroid/content/Context;Ljava/util/ArrayList;)V
    :latifi_fire_done
    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V
    return-void
.end method
"""

runnable = r""".class public final Lorg/rbmain/ui/LatifiLongPress$1;
.super Ljava/lang/Object;
.implements Ljava/lang/Runnable;
.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method
.method public run()V
    .locals 0
    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->fire()V
    return-void
.end method
"""
helper_path.write_text(helper, encoding="utf-8")
runnable_path.write_text(runnable, encoding="utf-8")

listener = listener_path.read_text(encoding="utf-8")
for signature in [
    ".method public onInterceptTouchEvent(Landroidx/recyclerview/widget/RecyclerView;Landroid/view/MotionEvent;)Z",
    ".method public onTouchEvent(Landroidx/recyclerview/widget/RecyclerView;Landroid/view/MotionEvent;)V",
]:
    _, _, block = method_block(listener, signature, signature)
    if "LatifiLongPress;->onTouch" not in block:
        raise RuntimeError(f"Touch tracking hook missing: {signature}")

for relative_path in [
    "smali_classes5/org/rbmain/ui/DialogsActivity$11.smali",
    "smali_classes5/org/rbmain/ui/DialogsActivity$51.smali",
]:
    callback = require_file(relative_path).read_text(encoding="utf-8")
    if "access$20800" not in callback or "LatifiLongPress;->" in callback:
        raise RuntimeError(f"Original native preview behavior was modified: {relative_path}")

print("Prepared Rubika-Pro 4.3.3: native chat taps and preview callbacks are preserved; a stationary 10-second hold opens local colors.")
