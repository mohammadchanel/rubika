from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-rubika-pro-4.3.5.py <decoded-apk-directory>")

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


def replace_method(path, signature, label, transform):
    source = path.read_text(encoding="utf-8")
    start, end, block = method_block(source, signature, label)
    updated = transform(block)
    if updated == block:
        raise RuntimeError(f"No patch was applied to {label}")
    path.write_text(source[:start] + updated + source[end:], encoding="utf-8")


metadata = require_file("apktool.yml")
meta = metadata.read_text(encoding="utf-8")
meta, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 435", meta)
meta, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.5", meta)
if code_count != 1 or name_count != 1:
    raise RuntimeError("Unexpected APK version metadata layout")
metadata.write_text(meta, encoding="utf-8")

dialogs_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity.smali")
dialogs = dialogs_path.read_text(encoding="utf-8")
if dialogs.count("->setOnItemClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemClickListenerExtended;)V") < 2:
    raise RuntimeError("Native main/search single-tap listeners are missing")
if dialogs.count("->setOnItemLongClickListener(Lorg/rbmain/ui/Components/RecyclerListView$OnItemLongClickListenerExtended;)V") < 2:
    raise RuntimeError("Native main/search long-press listeners are missing")
if "setTenSecondLongClick" in dialogs:
    raise RuntimeError("A legacy listener timeout override remains")
dialogs_path.write_text(dialogs, encoding="utf-8")

main_click = require_file("smali_classes5/org/rbmain/ui/DialogsActivity$$ExternalSyntheticLambda17.smali").read_text(encoding="utf-8")
search_click = require_file("smali_classes5/org/rbmain/ui/DialogsActivity$$ExternalSyntheticLambda40.smali").read_text(encoding="utf-8")
if "lambda$createView$9" not in main_click:
    raise RuntimeError("Main-list tap callback no longer delegates to the original click path")
if "lambda$createSearchViewPager$84" not in search_click:
    raise RuntimeError("Search-list tap callback no longer delegates to the original click path")

tap_method = (
    ".method private onItemClick(Landroid/view/View;ILandroidx/recyclerview/widget/RecyclerView$Adapter;FF)V"
)
if tap_method not in dialogs:
    raise RuntimeError("Original chat-list click implementation is missing")
if "new-instance v0, Lorg/rbmain/ui/ChatActivity;" not in dialogs:
    raise RuntimeError("Original click handler no longer constructs ChatActivity")
if "presentFragment(Lorg/rbmain/ui/ActionBar/BaseFragment;)Z" not in dialogs:
    raise RuntimeError("Original click handler no longer opens the conversation fragment")

touch_listener = require_file(
    "smali_classes4/org/rbmain/ui/Components/RecyclerListView$RecyclerListViewItemClickListener.smali"
).read_text(encoding="utf-8")
if "LatifiLongPress;->onTouch" in touch_listener:
    raise RuntimeError("Custom touch interception would interfere with native tap dispatch")

for relative_path in [
    "smali_classes5/org/rbmain/ui/DialogsActivity$11.smali",
    "smali_classes5/org/rbmain/ui/DialogsActivity$51.smali",
]:
    callback = require_file(relative_path).read_text(encoding="utf-8")
    if "access$20800" not in callback:
        raise RuntimeError(f"Original long-press/preview callback is missing: {relative_path}")
    if "LatifiLongPress;->ignoreNativeChatLongPress" in callback:
        raise RuntimeError(f"Original preview behavior was intercepted: {relative_path}")

colors_path = require_file("smali_classes5/org/rbmain/ui/LatifiLocalColors.smali")
colors = colors_path.read_text(encoding="utf-8")
if "show(Landroid/content/Context;Ljava/util/ArrayList;)V" not in colors:
    raise RuntimeError("The existing per-chat custom color/settings screen is missing")

chat_path = require_file("smali_classes4/org/rbmain/ui/ChatActivity.smali")
chat_source = chat_path.read_text(encoding="utf-8")
create_signature = ".method public createView(Landroid/content/Context;)Landroid/view/View;"
_, _, create_block = method_block(chat_source, create_signature, "ChatActivity.createView")
menu_anchor = "invoke-virtual {v8, v0}, Lorg/rbmain/ui/ActionBar/ActionBarMenu;->setRtlLayout(Z)V"
if create_block.count(menu_anchor) != 1:
    raise RuntimeError("The expected ChatActivity action-bar menu anchor was not found uniquely")
if "0x7a15" in create_block:
    raise RuntimeError("Custom settings toolbar item was already inserted")
create_updated = create_block.replace(
    menu_anchor,
    menu_anchor
    + "\n\n"
    + "    const/16 v0, 0x7a15\n"
    + '    const-string v1, "\u062a\u0646\u0638\u06cc\u0645\u0627\u062a"\n'
    + "    invoke-virtual {v8, v0, v1}, Lorg/rbmain/ui/ActionBar/ActionBarMenu;->addItem(ILjava/lang/CharSequence;)Lorg/rbmain/ui/ActionBar/ActionBarMenuItem;",
    1,
)
if create_updated == create_block:
    raise RuntimeError("Could not add the custom settings toolbar button")
chat_path.write_text(
    chat_source.replace(create_block, create_updated, 1),
    encoding="utf-8",
)

menu_callback_path = require_file("smali_classes4/org/rbmain/ui/ChatActivity$11.smali")
menu_handler = r""".method public onItemClick(I)V"""
def patch_chat_menu(block):
    if "0x7a15" in block or "LatifiChatSettings;->show" in block:
        raise RuntimeError("Custom settings click handler already exists")
    anchor = "    move/from16 v0, p1\n"
    if block.count(anchor) != 1:
        raise RuntimeError("Chat menu callback structure changed; refusing unsafe patch")
    hook = (
        anchor
        + "\n"
        + "    const/16 v2, 0x7a15\n"
        + "    if-ne v0, v2, :latifi_custom_chat_settings_next\n"
        + "    iget-object v2, p0, Lorg/rbmain/ui/ChatActivity$11;->this$0:Lorg/rbmain/ui/ChatActivity;\n"
        + "    invoke-static {v2}, Lorg/rbmain/ui/LatifiChatSettings;->show(Lorg/rbmain/ui/ChatActivity;)V\n"
        + "    return-void\n"
        + "    :latifi_custom_chat_settings_next\n"
    )
    return block.replace(anchor, hook, 1)

replace_method(menu_callback_path, menu_handler, "ChatActivity action-bar click callback", patch_chat_menu)

helper_path = base / "smali_classes5/org/rbmain/ui/LatifiChatSettings.smali"
if helper_path.exists():
    raise RuntimeError("LatifiChatSettings helper already exists")

helper = r""".class public final Lorg/rbmain/ui/LatifiChatSettings;
.super Ljava/lang/Object;

.method public static show(Lorg/rbmain/ui/ChatActivity;)V
    .locals 4

    if-eqz p0, :latifi_settings_done

    invoke-virtual {p0}, Lorg/rbmain/ui/ActionBar/BaseFragment;->getParentActivity()Landroid/app/Activity;
    move-result-object v0

    if-eqz v0, :latifi_settings_done

    new-instance v1, Ljava/util/ArrayList;
    invoke-direct {v1}, Ljava/util/ArrayList;-><init>()V

    invoke-virtual {p0}, Lorg/rbmain/ui/ChatActivity;->getDialogId()J
    move-result-wide v2

    invoke-static {v2, v3}, Ljava/lang/Long;->valueOf(J)Ljava/lang/Long;
    move-result-object v2

    invoke-virtual {v1, v2}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z

    invoke-static {v0, v1}, Lorg/rbmain/ui/LatifiLocalColors;->show(Landroid/content/Context;Ljava/util/ArrayList;)V

    :latifi_settings_done
    return-void
.end method
"""
helper_path.write_text(helper, encoding="utf-8")

menu_callback = menu_callback_path.read_text(encoding="utf-8")
if "0x7a15" not in menu_callback or "LatifiChatSettings;->show" not in menu_callback:
    raise RuntimeError("Custom settings button callback was not installed")
if "addItem(ILjava/lang/CharSequence;)Lorg/rbmain/ui/ActionBar/ActionBarMenuItem;" not in chat_path.read_text(encoding="utf-8"):
    raise RuntimeError("Custom settings toolbar button was not installed")

print("Prepared Rubika-Pro 4.3.5: native single-tap opening is preserved for main and search chat lists; each conversation has a Settings button that opens the existing per-chat custom color settings for that conversation.")
