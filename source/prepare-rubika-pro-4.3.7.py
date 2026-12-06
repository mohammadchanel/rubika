from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-rubika-pro-4.3.7.py <decoded-apk-directory>")

base = Path(sys.argv[1]).resolve()
if not base.is_dir():
    raise SystemExit(f"APK decode directory not found: {base}")


def require_file(relative_path):
    path = base / relative_path
    if not path.is_file():
        raise RuntimeError(f"Required file missing: {relative_path}")
    return path


def patch_method(path, signature, label, transform):
    source = path.read_text(encoding="utf-8")
    start = source.find(signature)
    if start < 0:
        raise RuntimeError(f"Method not found: {label}")
    end = source.find(".end method", start)
    if end < 0:
        raise RuntimeError(f"Method is incomplete: {label}")
    end += len(".end method")
    block = source[start:end]
    updated = transform(block)
    if updated == block:
        raise RuntimeError(f"No patch was applied to {label}")
    path.write_text(source[:start] + updated + source[end:], encoding="utf-8")


metadata = require_file("apktool.yml")
meta = metadata.read_text(encoding="utf-8")
meta, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 437", meta)
meta, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.7", meta)
if code_count != 1 or name_count != 1:
    raise RuntimeError("Unexpected APK version metadata layout")
metadata.write_text(meta, encoding="utf-8")

dialogs_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity.smali")


def patch_action_mode(block):
    if "0x7b04" in block:
        raise RuntimeError("The Open chat menu item already exists")
    anchor = '    const-string v1, "Archive"\n'
    if block.count(anchor) != 1:
        raise RuntimeError("The action-mode overflow submenu anchor is missing or ambiguous")
    addition = (
        "    const/16 v1, 0x7b04\n"
        "    const v2, 0x7f0806fd\n"
        '    const-string v3, "\u0628\u0627\u0632 \u06a9\u0631\u062f\u0646 \u0686\u062a"\n'
        "    invoke-virtual {v0, v1, v2, v3}, Lorg/rbmain/ui/ActionBar/ActionBarMenuItem;->addSubItem(IILjava/lang/CharSequence;)Lorg/rbmain/ui/ActionBar/ActionBarMenuSubItem;\n\n"
    )
    return block.replace(anchor, addition + anchor, 1)


patch_method(
    dialogs_path,
    ".method private createActionMode(Ljava/lang/String;)V",
    "DialogsActivity.createActionMode",
    patch_action_mode,
)

callback_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity$28.smali")


def patch_action_mode_callback(block):
    if "0x7b04" in block or "latifi_open_chat_" in block:
        raise RuntimeError("The Open chat action callback already exists")
    anchor = "    move/from16 v1, p1\n"
    if block.count(anchor) != 1:
        raise RuntimeError("The action-mode item callback entry is missing or ambiguous")
    hook = """    move/from16 v1, p1

    const/16 v2, 0x7b04
    if-ne v1, v2, :latifi_open_chat_continue

    iget-object v2, v0, Lorg/rbmain/ui/DialogsActivity$28;->this$0:Lorg/rbmain/ui/DialogsActivity;
    invoke-static {v2}, Lorg/rbmain/ui/DialogsActivity;->access$22500(Lorg/rbmain/ui/DialogsActivity;)Ljava/util/ArrayList;
    move-result-object v3
    if-eqz v3, :latifi_open_chat_done

    invoke-virtual {v3}, Ljava/util/ArrayList;->size()I
    move-result v4
    const/4 v5, 0x1
    if-ne v4, v5, :latifi_open_chat_done

    const/4 v4, 0x0
    invoke-virtual {v3, v4}, Ljava/util/ArrayList;->get(I)Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Ljava/lang/Long;
    invoke-virtual {v3}, Ljava/lang/Long;->longValue()J
    move-result-wide v4

    new-instance v6, Landroid/os/Bundle;
    invoke-direct {v6}, Landroid/os/Bundle;-><init>()V
    long-to-int v7, v4
    const/16 v8, 0x20
    shr-long/2addr v4, v8
    long-to-int v9, v4
    if-eqz v7, :latifi_open_chat_encrypted
    if-lez v7, :latifi_open_chat_group

    const-string v8, "user_id"
    invoke-virtual {v6, v8, v7}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V
    goto :latifi_open_chat_check

    :latifi_open_chat_group
    neg-int v7, v7
    const-string v8, "chat_id"
    invoke-virtual {v6, v8, v7}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V
    goto :latifi_open_chat_check

    :latifi_open_chat_encrypted
    const-string v8, "enc_id"
    invoke-virtual {v6, v8, v9}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V

    :latifi_open_chat_check
    invoke-virtual {v2}, Lorg/rbmain/ui/ActionBar/BaseFragment;->getMessagesController()Lorg/rbmain/messenger/MessagesController;
    move-result-object v10
    invoke-virtual {v10, v6, v2}, Lorg/rbmain/messenger/MessagesController;->checkCanOpenChat(Landroid/os/Bundle;Lorg/rbmain/ui/ActionBar/BaseFragment;)Z
    move-result v10
    if-eqz v10, :latifi_open_chat_done

    const/4 v11, 0x1
    invoke-static {v2, v11}, Lorg/rbmain/ui/DialogsActivity;->access$25200(Lorg/rbmain/ui/DialogsActivity;Z)V
    new-instance v12, Lorg/rbmain/ui/ChatActivity;
    invoke-direct {v12, v6}, Lorg/rbmain/ui/ChatActivity;-><init>(Landroid/os/Bundle;)V
    invoke-virtual {v2, v12}, Lorg/rbmain/ui/DialogsActivity;->presentFragment(Lorg/rbmain/ui/ActionBar/BaseFragment;)Z

    :latifi_open_chat_done
    return-void

    :latifi_open_chat_continue
"""
    return block.replace(anchor, hook, 1)


patch_method(
    callback_path,
    ".method public onItemClick(I)V",
    "DialogsActivity$28.onItemClick",
    patch_action_mode_callback,
)

dialogs = dialogs_path.read_text(encoding="utf-8")
callback = callback_path.read_text(encoding="utf-8")
if dialogs.count("0x7b04") != 1:
    raise RuntimeError("Open chat menu item was not installed exactly once")
if "msg_viewchats" not in require_file("res/values/public.xml").read_text(encoding="utf-8"):
    raise RuntimeError("The native Open chat menu icon resource is unavailable")
if "0x7b04" not in callback:
    raise RuntimeError("Open chat click handling is missing")
if "access$22500(Lorg/rbmain/ui/DialogsActivity;)Ljava/util/ArrayList;" not in callback:
    raise RuntimeError("Open chat does not use the native selected-dialog accessor")
if "checkCanOpenChat(Landroid/os/Bundle;Lorg/rbmain/ui/ActionBar/BaseFragment;)Z" not in callback:
    raise RuntimeError("Open chat does not perform native access validation")
if "ChatActivity;-><init>(Landroid/os/Bundle;)V" not in callback:
    raise RuntimeError("Open chat does not construct the native ChatActivity")
if "presentFragment(Lorg/rbmain/ui/ActionBar/BaseFragment;)Z" not in callback:
    raise RuntimeError("Open chat does not use native fragment navigation")
if "access$25200(Lorg/rbmain/ui/DialogsActivity;Z)V" not in callback:
    raise RuntimeError("Open chat does not close selection mode before navigation")

print("Prepared Rubika-Pro 4.3.7: added the Open chat menu action for one selected conversation and connected it to native ChatActivity navigation.")
