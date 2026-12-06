from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-rubika-pro-4.3.8.py <decoded-apk-directory>")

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
meta, code_count = re.subn(r"(?m)^(\s+versionCode:)\s*\d+\s*$", r"\g<1> 438", meta)
meta, name_count = re.subn(r"(?m)^(\s+versionName:)\s*.*$", r"\g<1> 4.3.8", meta)
if code_count != 1 or name_count != 1:
    raise RuntimeError("Unexpected APK version metadata layout")
metadata.write_text(meta, encoding="utf-8")

dialogs_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity.smali")


def patch_action_mode(block):
    if "0x7b04" not in block:
        raise RuntimeError("The version 4.3.7 Open chat menu item is missing")
    return block


patch_method(
    dialogs_path,
    ".method private createActionMode(Ljava/lang/String;)V",
    "DialogsActivity.createActionMode",
    patch_action_mode,
)

callback_path = require_file("smali_classes5/org/rbmain/ui/DialogsActivity$28.smali")


def patch_action_mode_callback(block):
    if "LatifiOpenSelectedChat;->open" in block:
        raise RuntimeError("The 4.3.8 native open-chat callback is already installed")
    anchor = "    const/16 v2, 0x7b04\n"
    if block.count(anchor) != 1:
        raise RuntimeError("The 4.3.7 Open chat callback anchor is missing or ambiguous")
    start = block.find(anchor)
    end_marker = "    :latifi_open_chat_continue\n"
    end = block.find(end_marker, start)
    if end < 0:
        raise RuntimeError("The previous 4.3.7 Open chat callback block is incomplete")
    end += len(end_marker)
    replacement = """    const/16 v2, 0x7b04
    if-ne v1, v2, :latifi_open_chat_continue

    iget-object v2, v0, Lorg/rbmain/ui/DialogsActivity$28;->this$0:Lorg/rbmain/ui/DialogsActivity;
    invoke-static {v2}, Lorg/rbmain/ui/LatifiOpenSelectedChat;->open(Lorg/rbmain/ui/DialogsActivity;)V
    return-void

    :latifi_open_chat_continue
"""
    return block[:start] + replacement + block[end:]


patch_method(
    callback_path,
    ".method public onItemClick(I)V",
    "DialogsActivity$28.onItemClick",
    patch_action_mode_callback,
)

helper_path = base / "smali_classes5/org/rbmain/ui/LatifiOpenSelectedChat.smali"
if helper_path.exists():
    raise RuntimeError("LatifiOpenSelectedChat helper already exists; use a clean decoded base APK")

helper = r""".class public final Lorg/rbmain/ui/LatifiOpenSelectedChat;
.super Ljava/lang/Object;

.method public static open(Lorg/rbmain/ui/DialogsActivity;)V
    .locals 18

    if-eqz p0, :latifi_open_done

    invoke-static {p0}, Lorg/rbmain/ui/DialogsActivity;->access$22500(Lorg/rbmain/ui/DialogsActivity;)Ljava/util/ArrayList;
    move-result-object v0
    if-eqz v0, :latifi_open_done

    invoke-virtual {v0}, Ljava/util/ArrayList;->size()I
    move-result v1
    const/4 v2, 0x1
    if-ne v1, v2, :latifi_open_done

    const/4 v1, 0x0
    invoke-virtual {v0, v1}, Ljava/util/ArrayList;->get(I)Ljava/lang/Object;
    move-result-object v0
    instance-of v1, v0, Ljava/lang/Long;
    if-eqz v1, :latifi_open_done
    check-cast v0, Ljava/lang/Long;
    invoke-virtual {v0}, Ljava/lang/Long;->longValue()J
    move-result-wide v3

    new-instance v5, Landroid/os/Bundle;
    invoke-direct {v5}, Landroid/os/Bundle;-><init>()V

    long-to-int v6, v3
    const/16 v7, 0x20
    shr-long/2addr v3, v7
    long-to-int v7, v3

    invoke-virtual {p0}, Lorg/rbmain/ui/ActionBar/BaseFragment;->getMessagesController()Lorg/rbmain/messenger/MessagesController;
    move-result-object v8
    if-eqz v8, :latifi_open_done

    if-eqz v6, :latifi_encrypted

    if-lez v6, :latifi_group

    const-string v9, "user_id"
    invoke-virtual {v5, v9, v6}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V
    goto :latifi_validate

    :latifi_group
    neg-int v9, v6
    invoke-static {v9}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v10
    invoke-virtual {v8, v10}, Lorg/rbmain/messenger/MessagesController;->getChat(Ljava/lang/Integer;)Lorg/rbmain/tgnet/TLRPC$Chat;
    move-result-object v10

    if-eqz v10, :latifi_put_chat_id
    iget-object v11, v10, Lorg/rbmain/tgnet/TLRPC$Chat;->migrated_to:Lorg/rbmain/tgnet/TLRPC$InputChannel;
    if-eqz v11, :latifi_put_chat_id

    const-string v12, "migrated_to"
    invoke-virtual {v5, v12, v6}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V
    iget v6, v11, Lorg/rbmain/tgnet/TLRPC$InputChannel;->channel_id:I
    neg-int v6, v6

    :latifi_put_chat_id
    const-string v9, "chat_id"
    neg-int v10, v6
    invoke-virtual {v5, v9, v10}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V
    goto :latifi_validate

    :latifi_encrypted
    if-eqz v7, :latifi_open_done
    const-string v9, "enc_id"
    invoke-virtual {v5, v9, v7}, Landroid/os/Bundle;->putInt(Ljava/lang/String;I)V

    :latifi_validate
    invoke-virtual {v8, v5, p0}, Lorg/rbmain/messenger/MessagesController;->checkCanOpenChat(Landroid/os/Bundle;Lorg/rbmain/ui/ActionBar/BaseFragment;)Z
    move-result v9
    if-eqz v9, :latifi_open_done

    invoke-virtual {p0}, Lorg/rbmain/ui/ActionBar/BaseFragment;->getParentActivity()Landroid/app/Activity;
    move-result-object v9
    if-eqz v9, :latifi_open_done

    const/4 v10, 0x1
    invoke-static {p0, v10}, Lorg/rbmain/ui/DialogsActivity;->access$25200(Lorg/rbmain/ui/DialogsActivity;Z)V

    invoke-virtual {p0}, Lorg/rbmain/ui/ActionBar/BaseFragment;->getNotificationCenter()Lorg/rbmain/messenger/NotificationCenter;
    move-result-object v11
    if-eqz v11, :latifi_open_done
    sget v12, Lorg/rbmain/messenger/NotificationCenter;->closeChats:I
    const/4 v13, 0x0
    new-array v13, v13, [Ljava/lang/Object;
    invoke-virtual {v11, v12, v13}, Lorg/rbmain/messenger/NotificationCenter;->postNotificationName(I[Ljava/lang/Object;)V

    sget-object v14, Lir/aaap/messengercore/model/ChannelOpenSource;->CHAT_LIST:Lir/aaap/messengercore/model/ChannelOpenSource;
    invoke-static {v5, v14}, Lorg/rbmain/ui/ChatActivity;->setSource(Landroid/os/Bundle;Lir/aaap/messengercore/model/ChannelOpenSource;)V

    new-instance v15, Lorg/rbmain/ui/ChatActivity;
    invoke-direct {v15, v5}, Lorg/rbmain/ui/ChatActivity;-><init>(Landroid/os/Bundle;)V
    invoke-virtual {p0, v15}, Lorg/rbmain/ui/DialogsActivity;->presentFragment(Lorg/rbmain/ui/ActionBar/BaseFragment;)Z

    :latifi_open_done
    return-void
.end method
"""
helper_path.write_text(helper, encoding="utf-8")

dialogs = dialogs_path.read_text(encoding="utf-8")
callback = callback_path.read_text(encoding="utf-8")
if dialogs.count("0x7b04") != 1:
    raise RuntimeError("Open chat menu item must exist exactly once")
if "LatifiOpenSelectedChat;->open(Lorg/rbmain/ui/DialogsActivity;)V" not in callback:
    raise RuntimeError("Open chat callback is not routed through the isolated helper")
if "access$22500(Lorg/rbmain/ui/DialogsActivity;)Ljava/util/ArrayList;" not in helper:
    raise RuntimeError("The helper does not read the selected dialog list")
if "migrated_to" not in helper or "getChat(Ljava/lang/Integer;)Lorg/rbmain/tgnet/TLRPC$Chat;" not in helper:
    raise RuntimeError("The helper does not preserve the native migrated-group handling")
if "checkCanOpenChat(Landroid/os/Bundle;Lorg/rbmain/ui/ActionBar/BaseFragment;)Z" not in helper:
    raise RuntimeError("The helper does not validate chat access")
if "NotificationCenter;->closeChats:I" not in helper:
    raise RuntimeError("The helper does not close the previous chat stack")
if "ChatActivity;->setSource(Landroid/os/Bundle;Lir/aaap/messengercore/model/ChannelOpenSource;)V" not in helper:
    raise RuntimeError("The helper does not apply the native chat-list source")
if "ChatActivity;-><init>(Landroid/os/Bundle;)V" not in helper:
    raise RuntimeError("The helper does not construct the native ChatActivity")
if "presentFragment(Lorg/rbmain/ui/ActionBar/BaseFragment;)Z" not in helper:
    raise RuntimeError("The helper does not use native fragment navigation")

print("Prepared Rubika-Pro 4.3.8: Open chat now uses the isolated native-flow helper modeled on Rubika 4.1.1, including migrated groups, closeChats notification, source tagging, and native ChatActivity navigation.")
