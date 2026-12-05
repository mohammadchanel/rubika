from pathlib import Path
import re
import sys

base = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if base is None or not base.is_dir():
    raise SystemExit("Usage: prepare-rubika-pro-4.3.2.py <decoded-apk-directory>")


def require_file(relative_path):
    path = base / relative_path
    if not path.is_file():
        raise RuntimeError(f"Required file missing: {relative_path}")
    return path


def replace_once(content, old, new, label):
    count = content.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label}, found {count}")
    return content.replace(old, new, 1)


def patch_extended_listener(path):
    content = path.read_text(encoding="utf-8")
    method = ".method public onItemClick(Landroid/view/View;IFF)Z"
    start = content.index(method)
    end = content.index(".end method", start)
    block = content[start:end]
    if "LatifiLongPress;->start" not in block:
        block = replace_once(
            block,
            "    .locals 8\n",
            """    .locals 8

    instance-of v0, p1, Lorg/rbmain/ui/Cells/DialogCell;

    if-eqz v0, :latifi_original_long_click

    invoke-static {p1}, Lorg/rbmain/ui/LatifiLongPress;->start(Landroid/view/View;)Z

    move-result v0

    return v0

    :latifi_original_long_click
""",
            "dialog-cell long-click entry point",
        )
        content = content[:start] + block + content[end:]

    method = ".method public onMove(FF)V
    start = content.index(method)
    end = content.index(".end method", start)
    block = content[start:end]
    if "LatifiLongPress;->onMove" not in block:
        block = replace_once(
            block,
            "    .locals 1\n",
            """    .locals 1


    invoke-static {p1, p2}, Lorg/rbmain/ui/LatifiLongPress;->onMove(FF)Y

    move-result v0

    if-nez v0, :latifi_skip_preview_move

"",
            "dialog-cell movement handler",
        )
        block += "    :latifi_skip_preview_move\n\n    return-void\n"
        content = content[:start] + block + content[end:]

    method = ".method public onLongClickRelease()V"
    start = content.index(method)
    end = content.index(".end method", start)
    block = content[start:end]
    if "LatifiLongPress;->release" not in block:
        block = replace_once(
            block,
            "    .locals 2\n",
            """    .locals 2

    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->release()Z

    move-result v0

    if-nez v0, :latifi_skip_preview_release

"",
            "dialog-cell long-click release handler",
        )
        block += "    :latifi_skip_preview_release\n\n    return-void\n"
        content = content[:start] + block + content[end:]

    path.write_text(content, encoding="utf-8")


metadata = require_file("apktool.yml")
content = metadata.read_text(encoding="utf-8")
content, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 432", content)
content, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.2", content)
if code_count != 1 or name_count != 1:
    raise RuntimeError("Unexpected APK version metadata")
metadata.write_text(content, encoding="utf-8")

colors_path = require_file("smali_classes5/org/rbmain/ui/LatifiLocalColors.smali")
colors = colors_path.read_text(encoding="utf-8")
helper_start = colors.find(".method public static setTenSecondLongClick(")
if helper_start >= 0:
    helper_end = colors.find(".end method", helper_start)
    if helper_end < 0:
        raise RuntimeError("Incomplete old long-click helper")
    helper_end += len(".end method")
    colors = colors[:helper_start] + colors[helper_end:]
    colors_path.write_text(colors, encoding="utf-8")

dialogs_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity.smali")
dialogs = dialogs_path.read_text(encoding="utf-8")
for old, new in [
    (
        "invoke-static {v0, v1}, Lorg/rbmain/ui/LatifiLocalColors;->setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
        "invoke-virtual {v0, v1}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    ),
    (
        "invoke-static {v0, v2}, Lorg/rbmain/ui/LatifiLocalColors;->setTenSecondLongClick(Lorg/rbmain/ui/Components/RecyclerListView;Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
        "invoke-virtual {v0, v2}, Lorg/rbmain/ui/Components/RecyclerListView;->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V",
    ),
]:
    count = dialogs.count(old)
    if count > 1:
        raise RuntimeError(f"Duplicate old long-click registration: {count}")
    if count == 1:
        dialogs = dialogs.replace(old, new, 1)
if "setOnItemClickListener" not in dialogs:
    raise RuntimeError("Original short-tap listener is missing")
if "setTenSecondLongClick" in dialogs:
    raise RuntimeError("Old long-click override was not removed")
if "setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V" not in dialogs:
    raise RuntimeError("Original native long-click registration was not restored")
dialogs_path.write_text(dialogs, encoding="utf-8")

patch_extended_listener(require_file("smali_classes5/org/rbmain/ui/DialogsActivity$11.smali"))
patch_extended_listener(require_file("smali_classes5/org/rbmain/ui/DialogsActivity$51.smali"))

helper_path = base / "smali_classes5/org/rbmain/ui/LatifiLongPress.smali"
runnable_path = base / "smali_classes5/org/rbmain/ui/LatifiLongPress$1.smali"
if helper_path.exists() or runnable_path.exists():
    raise RuntimeError("The local long-press helper already exists")

helper = r""".class public final Lorg/rbmain/ui/LatifiLongPress;
.super Ljava/lang/Object;

.field private static final handler:Landroid/os/Handler;
.field private static active:Z
.field private static context:Landroid/content/Context;
.field private static dialogId:J
.field private static movement:F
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

.method public static start(Landroid/view/View;)Z
    .locals 10

    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->release()Z

    instance-of v0, p0, Lorg/rbmain/ui/Cells/DialogCell;

    if-eqz v0, :latifi_not_dialog

    check-cast p0, Lorg/rbmain/ui/Cells/DiallogCell;

    invoke-virtual {p0}, Lorg/rbmain/ui/Cells/DiallogCell;->getDialogId()J

    move-result-wide v0

    const-wide/16 v2, 0x0

    cmp-long v2, v0, v2

    if-exq v2, :latifi_not_dialog

    sput-wide v0, Lorg/rbmain/ui/LatifiLongPress;->dialogId:J

    invoke-virtual {p0}, Landroid/view/View;->getContext()Landroid/content/Context;

    move-result-object v2

    sput-object v2, Lorg/rbmain/ui/LatifiLongPress;->context:Landroid/content/Context;

    invoke-static {v2}, Landroid/view/ViewConfiguration;->get(Landroid/content/Context;)Landroid/view/ViewConfiguration;

    move-result-object v3

    invoke-virtual {v3}, Landroid/view/ViewConfiguration;->getScaledTouchSlop()I

    move-result v4

    int-to-float v4, v4

    sput v4, Lorg/rbmain/ui/LatifiLongPress;->touchSlop:F

    const/4 v4, 0x1

    sput-boolean v4, Lorg/rbmain/ui/LatifiLongPress;->active:

    const/4 v4, 0x0

    sput v4, Lorg/rbmain/ui/LatifiLongPress;->movement:F

    invoke-static {}, Landroid/view/ViewConfiguration;->getTapTimeout()I

    move-result v4

    int-to-long v4, v4

    invoke-static {}, Landroid/view/ViewConfiguration;->getLongPressTimeout()I

    move-result v6

    int-to-long v6, v6

    const-wide/16 v8, 0x2710

    sub-long/2addr v8, v4

    sub-long/2addr v8, v6

    const-wide/16 v4, 0x1

    cmp-long v6, v8, v4

    if-lez v6, :latifi_min_delay

    goto :latifi_schedule

    :latifi_min_delay

    move-wide v8, v4

    :latifi_schedule

    new-instance v4, Lorg/rbmain/ui/LatifiLongPress;$1;

    invoke-direct {v4}, Lorg/rbmain/ui/LatifiLongPress$1;-><init>()V

    sput-object v4, Lorg/rbmain/ui/LatifiLongPress;->pending:Ljava/lang/Runnable;

    sget-object v5, Lorg/rbmain/ui/LatifiLongPress;->handler:Landroid/os/Handler;

    invoke-virtual {v5, v4, v8, v9}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z

    const/4 v0, 0x1

    return v0

    :latifi_not_dialog

    const/4 v0, 0x0

    return v0
.end method

.method public static onMove(FF)[Z
    .locals 4

    sget-boolean v0, Lorg/rbmain/ui/LatifiLongPress;->active:Z

    if-eqz v0, :latifi_not_active

    invoke-static {p0}, Ljava/lang/Math;->abs(F)F

    move-result v0

    invoke-static {p1}, Ljava/lang/Math;->abs(F)F

    move-result v1

    add-float/2addr v0, v1

    sget v1, Lorg/rbmain/ui/LatifiLongPress;->movement:F

    add-float/2addr v1, v0

    sput v1, Lorg/rbmain/ui/LatifiLongPress;->movement:F

    sget v2, Lorg/rbmain/ui/LatifiLongPress;->touchSlop:F

    cmpl-float v3, v1, v2

    if-lez v3, :latifi_move_done

    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V

    :latifi_move_done

    const/4 v0, 0x1

    return v0

    :latifi_not_active

    const/4 v0, 0x0

    return v0
.end method

.method public static release()Z
    .locals 2

    sget-boolean v1, Lorg/rbmain/ui/LatifiLongPress;->active:Z

    invoke-static {}, Lorg/rbmain/ui/LatifiLongPress;->cancelPending()V

    const/4 v0, 0x0

    sput-boolean v0, Lorg/rbmain/ui/LatifiLongPress;->active:Z

    return v1
.end method

.method private static cancelPending()V
    .locals 2

    sget-object v0, Lorg/rbmain/ui/LatifiLongPress;->pending:Ljava/lang/Runnable;

    if-eqz v0, :latifi_clear_state

    sget-object v1, Lorg/rbmain/ui/LatifiLongPress;->handler:Landroid/os/Handler;

    invoke-virtual {v1, v0}, Landroid/os/Handler;->removeCallbacks(Ljava/lang/Runnable;)V

    :latifi_clear_state

    const/4 v0, 0x0

    sput-object v0, Lorg/rbmain/ui/LatifiLongPress;->pending:Ljava/lang/Runnable;

    sput-object v0, Lorg/rbmain/ui/LatifiLongPress;->context:Landroid/content/Context;

    const-wide/16 v0, 0x0

    sput-wide v0, Lorg/rbmain/ui/LatifiLongPress;->dialogId:J

    return-void
.end method

.method public static fire()V
    .locals 5

    sget-object v0, Lorg/rbmain/ui/LatifiLongPress;->context:Landroid/content/Context;

    if-eqz v0, :latifi_fire_done

    sget-wide v1, Lorg/rbmain/ui/LatifiLongPress;->dialogId:J

    const-wide/16 v3, 0x0

    cmp-long v3, v1, v3

    if-eqz v3, :latifi_fire_done

    new-instance v3, Ljava/util/ArrayList;

    invoke-direct {v3}, Ljava/util/ArrayList;-><init>()V

    invoke-static {v1, v2}, Ljava/lang/Long;->valueOf(J)Ljava/lang/Long;

    move-result-object v1

    invoke-virtual {v3, v1}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z

    invoke-static {v0, v3}, Lorg/rbmain/ui/LatifiLocalColors;->show(Landroid/content/Context;Ljava/util/ArrayList;)V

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

if "LatifiLongPress;->start" not in require_file("smali_classes5/org/rbmain/ui/DialogsActivity$11.smali").read_text(encoding="utf-8"):
    raise RuntimeError("Main dialog long-press color hook is missing")
print("Prepared Rubika-Pro 4.3.2: single tap stays native; a stationary 10-second hold opens local colors")
