#!/usr/bin/env python3
"""Build the "Add Reminders from JSON" Apple Shortcut from source.

Writes two files next to this script:
  Add Reminders from JSON.plist      the unsigned shortcut, as readable XML (review and diff this)
  Add Reminders from JSON.shortcut   the signed file people import (double-click it on a Mac)

Signing uses macOS's `shortcuts sign --mode anyone`, which sends the shortcut to Apple to be signed,
so it needs a Mac signed in to iCloud. Use --no-sign to write only the .plist.

Run it with the JSON file as input:
  shortcuts run "Add Reminders from JSON" --input-path reminders.json
or from the Shortcuts app, where it asks you to pick the file.

What the shortcut does, step by step:
  1. Receives reminders.json as its input (or asks for the file when it has none).
  2. Get Dictionary from Input: the JSON list written by reminders_prep.py.
  3. Repeat with Each item:
       Get Dictionary Value for title, list, due, notes, priority, flagged, url;
       Get Dates from Input on `due`;
       Add New Reminder with all of them, alerting at the due time.
  4. Delete Files: reminders.json, so the next prep run starts a new batch.
  5. Show Notification: "Added N reminders".

The JSON keys and values are the contract in reminders_prep.py's SCHEMA_KEYS; keep them in step.
"""
import argparse
import plistlib
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

NAME = "Add Reminders from JSON"
HERE = Path(__file__).resolve().parent
OBJ = "￼"                  # placeholder character Shortcuts uses for a variable inside text

# Fixed UUIDs keep the generated file stable from build to build, so diffs show real changes only.
_NS = uuid.UUID("6f1d2a8e-6c55-4f1e-9b7a-2f0b5c1d9e10")


def uid(name):
    return str(uuid.uuid5(_NS, name)).upper()


def action(identifier, **params):
    return {"WFWorkflowActionIdentifier": f"is.workflow.actions.{identifier}", "WFWorkflowActionParameters": params}


def output(action_uuid, name):
    """Reference to an earlier action's output, used as a whole parameter value."""
    return {"Value": {"OutputName": name, "OutputUUID": action_uuid, "Type": "ActionOutput"},
            "WFSerializationType": "WFTextTokenAttachment"}


def text(action_uuid, name):
    """Text made of just an earlier action's output (for text parameters)."""
    return {"Value": {"attachmentsByRange": {"{0, 1}": {"OutputName": name, "OutputUUID": action_uuid,
                                                         "Type": "ActionOutput"}},
                      "string": OBJ},
            "WFSerializationType": "WFTextTokenString"}


SHORTCUT_INPUT = {"Value": {"Type": "ExtensionInput"}, "WFSerializationType": "WFTextTokenAttachment"}

REPEAT_ITEM = {"Value": {"Type": "Variable", "VariableName": "Repeat Item"},
               "WFSerializationType": "WFTextTokenAttachment"}

# JSON key -> name shown in the Shortcuts editor for that value
FIELDS = [("title", "Title"), ("list", "List Name"), ("due", "Due"), ("notes", "Notes"),
          ("priority", "Priority"), ("flagged", "Flagged"), ("url", "URL")]


def build():
    dictionary, due_date, count = uid("dictionary"), uid("due-date"), uid("count")
    loop = uid("repeat")
    actions = [
        # The JSON file arrives as the shortcut's input: from `shortcuts run ... -i reminders.json`, or,
        # when run from the Shortcuts app with no input, from the file picker (WFWorkflowNoInputBehavior).
        # Reading it from a fixed folder needs a folder link that Shortcuts makes itself; deferred for now.
        # reminders.json is a top-level JSON list. Get Dictionary from Input turns that into ONE item holding
        # the whole list, and Get Dictionary Value then crashes on it (NSArray objectForKey:). So wrap the
        # text as {"items": [...]}, read that, and loop over "items", which is a proper list of dictionaries.
        # Shortcut Input can't go straight into a Text action (the runner crashes), so read it as text first.
        action("detect.text", UUID=uid("file-text"), CustomOutputName="File Text", WFInput=SHORTCUT_INPUT),
        action("gettext", UUID=uid("wrapped"), WFTextActionText={
            "Value": {"attachmentsByRange": {"{10, 1}": {"OutputName": "File Text", "OutputUUID": uid("file-text"),
                                                          "Type": "ActionOutput"}},
                      "string": f'{{"items": {OBJ}}}'},
            "WFSerializationType": "WFTextTokenString"}),
        action("detect.dictionary", UUID=uid("wrapper"), WFInput=output(uid("wrapped"), "Text")),
        action("getvalueforkey", UUID=dictionary, CustomOutputName="Reminders", WFGetDictionaryValueType="Value",
               WFDictionaryKey="items", WFInput=output(uid("wrapper"), "Dictionary")),
        action("repeat.each", GroupingIdentifier=loop, WFControlFlowMode=0, WFInput=output(dictionary, "Reminders")),
    ]
    for key, label in FIELDS:
        actions.append(action("getvalueforkey", UUID=uid(key), CustomOutputName=label,
                              WFGetDictionaryValueType="Value", WFDictionaryKey=key, WFInput=REPEAT_ITEM))
    actions += [
        action("detect.date", UUID=due_date, CustomOutputName="Due Date", WFInput=output(uid("due"), "Due")),
        action("addnewreminder", UUID=uid("reminder"),
               WFCalendarItemTitle=text(uid("title"), "Title"),
               WFCalendarDescriptor=output(uid("list"), "List Name"),
               WFAlertEnabled="Alert",
               WFAlertCondition="At Time",
               WFAlertCustomTime=text(due_date, "Due Date"),  # a text field: a bare attachment is dropped
               WFCalendarItemNotes=text(uid("notes"), "Notes"),
               WFPriority=output(uid("priority"), "Priority"),
               WFFlag=output(uid("flagged"), "Flagged"),
               WFURL=text(uid("url"), "URL")),
        action("repeat.each", UUID=uid("repeat-end"), GroupingIdentifier=loop, WFControlFlowMode=2),
        action("count", UUID=count, WFCountType="Items", Input=output(dictionary, "Reminders")),
        action("file.delete", UUID=uid("delete"), WFDeleteImmediatelyDelete=False, WFInput=SHORTCUT_INPUT),
        action("notification", UUID=uid("notify"), WFNotificationActionTitle=NAME,
               WFNotificationActionBody={"Value": {"attachmentsByRange": {"{6, 1}": {
                   "OutputName": "Count", "OutputUUID": count, "Type": "ActionOutput"}},
                   "string": f"Added {OBJ} reminder(s)"}, "WFSerializationType": "WFTextTokenString"}),
    ]
    return {
        "WFWorkflowActions": actions,
        "WFWorkflowClientVersion": "4018.0.4",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {"WFWorkflowIconGlyphNumber": 61704, "WFWorkflowIconStartColor": -2873601},
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": ["WFGenericFileContentItem"],
        "WFWorkflowNoInputBehavior": {"Name": "WFWorkflowNoInputBehaviorAskForInput",
                                      "Parameters": {"ItemClass": "WFGenericFileContentItem"}},
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowHasOutputFallback": False,
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowTypes": [],
        "WFQuickActionSurfaces": [],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-sign", action="store_true", help="write only the unsigned .plist")
    args = ap.parse_args()

    workflow = build()
    src = HERE / f"{NAME}.plist"
    src.write_bytes(plistlib.dumps(workflow, fmt=plistlib.FMT_XML, sort_keys=True))
    print(f"Wrote {src.name}")
    if args.no_sign:
        return
    out = HERE / f"{NAME}.shortcut"
    with tempfile.TemporaryDirectory() as tmp:
        # `shortcuts sign` only accepts a binary plist with a .shortcut extension.
        unsigned = Path(tmp) / f"{NAME}.shortcut"
        unsigned.write_bytes(plistlib.dumps(workflow, fmt=plistlib.FMT_BINARY))
        r = subprocess.run(["shortcuts", "sign", "--mode", "anyone", "--input", str(unsigned), "--output", str(out)],
                           capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        sys.exit(f"shortcuts sign failed ({r.returncode}): {(r.stderr or r.stdout).strip()}")
    print(f"Signed {out.name}")


if __name__ == "__main__":
    main()
