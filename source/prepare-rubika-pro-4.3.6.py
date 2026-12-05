from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-rubika-pro-4.3.6.py <decoded-apk-directory>")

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
meta, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 436", meta)
meta, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.6", meta)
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
click_method = ".method private onItemClick(Landroid/view/View;ILandroidx/recyclerview/widget/RecyclerView$Adapter;FF)V"
if click_method not in dialogs:
    raise RuntimeError("Original chat list click implementation is missing")
if "new-instance v0, Lorg/rbmain/ui/ChatActivity;" not in dialogs:
    raise RuntimeError("Original chat list no longer constructs ChatActivity")
if "presentFragment(Lorg/rbmain/ui/ActionBar/BaseFragment;)Z" not in dialogs:
    raise RuntimeError("Original chat list no longer opens ChatActivity")

touch_path = require_file(
    "smali_classes4/org/rbmain/ui/Components/RecyclerListView$RecyclerListViewItemClickListener.smali"
)
touch = touch_path.read_text(encoding="utf-8")
if "LatifiLongPress;->onTouch" in touch:
    raise RuntimeError("Custom touch interception would interfere with native tap dispatch")

for relative_path in [
    "smali_classes5/org/rbmain/ui/DialogsActivity$11.smali",
    "smali_classes5/org/rbmain/ui/DialogsActivity$51.smali",
]:
    callback = require_file(relative_path).read_text(encoding="utf-8")
    if "access$20800" not in callback:
        raise RuntimeError(f"Original preview/long-press callback is missing: {relative_path}")
    if "LatifiLongPress;->ignoreNativeChatLongPress" in callback:
        raise RuntimeError(f"Native preview behavior was intercepted: {relative_path}")

colors_path = require_file("smali_classes5/org/rbmain/ui/LatifiLocalColors.smali")
colors = colors_path.read_text(encoding="utf-8")
if "show(Landroid/content/Context;Ljava/util/ArrayList;)V" not in colors:
    raise RuntimeError("Existing per-chat local color settings screen is missing")

chat_path = require_file("smali_classes4/org/rbmain/ui/ChatActivity.smali")
chat_source = chat_path.read_text(encoding="utf-8")
menu_anchor = "invoke-virtual {v0}, Lorg/rbmain/ui/ActionBar/ActionBar;->createMenu()Lorg/rbmain/ui/ActionBar/ActionBarMenu;"
if chat_source.count(menu_anchor) != 1:
    raise RuntimeError("ChatActivity main action-bar createMenu anchor is not unique")
if "LatifiChatSettings;->addButton" in chat_source:
    raise RuntimeError("The safe toolbar helper is already installed")
menu_pos = chat_source.find(menu_anchor)
result_anchor = "move-result-object v8"
result_pos = chat_source.find(result_anchor, menu_pos + len(menu_anchor))
if result_pos < 0:
    raise RuntimeError("ChatActivity main menu result register was not found")
insert_pos = result_pos + len(result_anchor)
chat_source = (
    chat_source[:insert_pos]
    + "\n\n    invoke-static {v8}, Lorg/rbmain/ui/LatifiChatSettings;->addButton(Lorg/rbmain/ui/ActionBar/ActionBarMenu;)V"
    + chat_source[insert_pos:]
)
chat_path.write_text(chat_source, encoding="utf-8")

helper_path = base / "smali_classes5/org/rbmain/ui/LatifiChatSettings.smali"
if helper_path.exists():
    raise RuntimeError("LatifiChatSettings helper already exists in the source APK")

helper = r""".class public final Lorg/rbmain/ui/LatifiChatSettings;
.super Ljava/lang/Object;

.method public static addButton(Lorg/rbmain/ui/ActionBar/ActionBarMenu;)V
    .locals 2

    if-eqz p0, :latifi_add_button_done

    const/16 v0, 0x7a15
    const-string v1, "\u062a\u0646\u0638\u06cc\u0645\u0627\u062a"
    invoke-virtual {p0, v0, v1}, Lorg/rbmain/ui/ActionBar/ActionBarMenu;->addItem(ILjava/lang/CharSequence;)Lorg/rbmain/ui/ActionBar/ActionBarMenuItem;
    move-result-object v0

    :latifi_add_button_done
    return-void
.end method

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

menu_callback_path = require_file("smali_classes4/org/rbmain/ui/ChatActivity$11.smali")
menu_handler = ".method public onItemClick(I)V"


def patch_chat_menu(block):
    if "0x7a15" in block or "LatifiChatSettings;->show" in block:
        raise RuntimeError("Custom settings click handler already exists")
    anchor = "    move/from16 v0, p1\n"
    if block.count(anchor) != 1:
        raise RuntimeError("ChatActivity action-bar click callback structure changed")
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


replace_method(
    menu_callback_path,
    menu_handler,
    "ChatActivity action-bar click callback",
    patch_chat_menu,
)

chat_source = chat_path.read_text(encoding="utf-8")
menu_callback = menu_callback_path.read_text(encoding="utf-8")
if "LatifiChatSettings;->addButton(Lorg/rbmain/ui/ActionBar/ActionBarMenu;)V" not in chat_source:
    raise RuntimeError("Settings button safe helper call was not installed")
if "LatifiChatSettings;->show(Lorg/rbmain/ui/ChatActivity;)V" not in menu_callback:
    raise RuntimeError("Settings button click callback was not installed")
if "LatifiLocalColors;->show(Landroid/content/Context;Ljava/util/ArrayList;)V" not in helper:
    raise RuntimeError("Settings helper does not open the existing local color screen")

print("Prepared Rubika-Pro 4.3.6: native single-tap chat navigation is preserved; the per-chat Settings button is added through an isolated helper without reusing ChatActivity.createView registers.")


import xml.etree.ElementTree as ET

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ANDROID = "{" + ANDROID_NS + "}"
ET.register_namespace("android", ANDROID_NS)

manifest_path = require_file("AndroidManifest.xml")
manifest_tree = ET.parse(manifest_path)
manifest_root = manifest_tree.getroot()
application = manifest_root.find("application")
if application is None:
    raise RuntimeError("AndroidManifest.xml has no application element")

raster_icon = require_file("res/mipmap/ic_launcher.png")
adaptive_icon = require_file("res/mipmap-anydpi-v26/ic_launcher.xml")
round_icon = require_file("res/mipmap-anydpi-v26/ic_launcher_round.xml")

for icon_path in (adaptive_icon, round_icon):
    icon_root = ET.parse(icon_path).getroot()
    icon_tag = icon_root.tag.rsplit("}", 1)[-1]
    layer_tags = {child.tag.rsplit("}", 1)[-1] for child in list(icon_root)}
    if icon_tag != "adaptive-icon" or not {"background", "foreground"}.issubset(layer_tags):
        raise RuntimeError(f"Launcher adaptive icon is incomplete: {icon_path.relative_to(base)}")

application.set(ANDROID + "icon", "@mipmap/ic_launcher")
application.set(ANDROID + "roundIcon", "@mipmap/ic_launcher_round")

launcher_activity = None
for activity in application.findall("activity"):
    if activity.get(ANDROID + "name") == "org.rbmain.ui.LaunchActivity":
        launcher_activity = activity
        break

if launcher_activity is None:
    raise RuntimeError("Main LaunchActivity is missing from AndroidManifest.xml")

is_launcher = False
for intent_filter in launcher_activity.findall("intent-filter"):
    actions = {
        item.get(ANDROID + "name")
        for item in intent_filter.findall("action")
    }
    categories = {
        item.get(ANDROID + "name")
        for item in intent_filter.findall("category")
    }
    if "android.intent.action.MAIN" in actions and "android.intent.category.LAUNCHER" in categories:
        is_launcher = True
        break

if not is_launcher:
    raise RuntimeError("LaunchActivity does not declare the MAIN/LAUNCHER intent filter")

launcher_activity.set(ANDROID + "icon", "@mipmap/ic_launcher")
manifest_tree.write(manifest_path, encoding="utf-8", xml_declaration=True)

verified_root = ET.parse(manifest_path).getroot()
verified_app = verified_root.find("application")
verified_launcher = next(
    (
        activity for activity in verified_app.findall("activity")
        if activity.get(ANDROID + "name") == "org.rbmain.ui.LaunchActivity"
    ),
    None,
)
if verified_app.get(ANDROID + "icon") != "@mipmap/ic_launcher":
    raise RuntimeError("Application launcher icon was not assigned")
if verified_app.get(ANDROID + "roundIcon") != "@mipmap/ic_launcher_round":
    raise RuntimeError("Application round launcher icon was not assigned")
if verified_launcher is None or verified_launcher.get(ANDROID + "icon") != "@mipmap/ic_launcher":
    raise RuntimeError("LaunchActivity launcher icon was not assigned")

print("PASS: application and LaunchActivity both reference the original launcher icon; adaptive and raster icon assets are present.")
