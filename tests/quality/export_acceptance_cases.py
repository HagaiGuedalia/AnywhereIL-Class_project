"""Generate reviewable Azure Test Plans cases; never writes to Azure itself.

Use --assignee with an authorized Azure identity locally before import. The
checked-in CSV deliberately leaves personal assignees empty. Cases are Design,
not a claim that a human ran/accepted them. Story IDs must be linked as Tested By
in the selected plan/suite, rather than inferred from the title alone.
"""
import argparse
import csv
from pathlib import Path

CASES = [
 (213,"Sign in, return and revoke session", "Development app; fresh synthetic guest; current password known.",[
  ("Open protected Requests while signed out", "Sign-in page preserves return destination"),
  ("Enter incorrect password, then the correct synthetic password", "First attempt rejected; correct attempt returns to Requests"),
  ("Sign out, reload and request /api/profile", "Protected API returns401; session is revoked")]),
 (217,"Register guest and persist institution", "DEMO_MODE development; active synthetic institution1; unique example.test email.",[
  ("Open guest sign-up and leave phone/institution/consent empty", "Form prevents registration and identifies required fields"),
  ("Enter name, valid phone, institution1, unique email,10+ character password and consent", "Account created as guest; never admin"),
  ("Reload Profile", "Saved name, phone and institution persist")]),
 (221,"Approve a host application", "Fresh synthetic host and separate synthetic admin session.",[
  ("Register host with family name, phone and supported city", "Application is pending; admin notification exists"),
  ("Try to fetch matches while pending", "Server returns403"),
  ("Admin approves; host refreshes Matches", "Approved host can view eligible requests")]),
 (194,"Submit request with meals and multiple cities", "Authenticated synthetic guest; future Friday or holiday from calendar.",[
  ("Choose two cities, two guests, meals and sleeping", "All selected requirements are visible before submission"),
  ("Submit once and reload Requests", "One request persists; Friday normalizes to Saturday"),
  ("Inspect matching host view", "Saved meals and sleeping needs appear without private contacts")]),
 (227,"Enforce capacity under concurrent acceptance", "Two synthetic guests, approved host capacity2, same canonical Saturday.",[
  ("Each guest creates a two-person request for the host city", "Both requests initially qualify independently"),
  ("Submit concurrent acceptance operations for both requests", "Exactly one succeeds; the other is rejected without overbooking"),
  ("Reload Schedule and guest Requests", "Only the accepted request is scheduled; both sides agree")]),
 (230,"Accept one multi-city request and release contacts", "Synthetic multi-city request and approved matching host; separate guest session.",[
  ("Read request before acceptance", "No unauthorized phone/email/address is exposed"),
  ("Host accepts request", "Request becomes accepted and disappears from all other open matches"),
  ("Guest and assigned host reload details", "Only the two authorized participants receive each other's contacts")]),
 (228,"Hide for one host only", "Two approved synthetic hosts in same city and one eligible request.",[
  ("First host hides the request and reloads Matches", "Request stays hidden for this host"),
  ("Second host opens Matches", "Request remains available to the second host"),
  ("Guest opens Requests", "Request remains open and has not been cancelled")]),
 (200,"Confirm cancellation and release capacity", "Accepted future synthetic request; guest and host sessions.",[
  ("Guest selects Cancel and dismisses confirmation", "Request remains accepted"),
  ("Guest confirms cancellation and reloads", "Request is cancelled and unavailable to matching hosts"),
  ("Host opens Notifications and Matches", "Cancellation notification exists; capacity is released")]),
 (202,"Submit feedback only after hosting", "Synthetic accepted request; test fixture has a past hosting date; participant accounts.",[
  ("Attempt feedback on an unrelated or future request", "Server rejects unauthorized/premature feedback"),
  ("Participant submits rating1–5 and free text after hosting", "Feedback persists and is listed for admin review"),
  ("Submit second feedback by same author/request", "Duplicate is rejected; original is preserved")]),
 (187,"Export the same filtered request set", "Synthetic admin; open/accepted requests across at least two cities/dates.",[
  ("Apply status, city and date filters in Requests dashboard", "Only matching records appear"),
  ("Download CSV without changing filters", "CSV contains exactly the filtered request IDs, with UTF-8 Hebrew"),
  ("Open in target Excel and inspect audit", "File opens correctly; export/admin access is logged")]),
 (242,"Handle public and authenticated support", "Public browser, synthetic guest and separate admin session.",[
  ("Send a public support form with a synthetic contact address", "Confirmation and stored ticket are created"),
  ("Guest sends a separate authenticated ticket; admin replies/resolves", "Admin sees both kinds and updates correct ticket"),
  ("Guest reloads own support view", "Reply/status persist; other users' tickets are not visible")]),
 (255,"Export and delete owned account data", "Fresh synthetic guest with request and photo; password known; never use real user data.",[
  ("Download personal export and inspect another guest's access", "Export contains only owned data; cross-user access denied"),
  ("Cancel deletion confirmation, then confirm with correct password", "Cancellation preserves account; confirmed operation deletes owned active data"),
  ("Reload and use old session from second process", "Both return401; owned photo/session/request data are removed; retention in backups remains documented")]),
]

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="docs/AZURE_ACCEPTANCE_CASES.csv")
    parser.add_argument("--assignee",default="")
    args=parser.parse_args()
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="",encoding="utf-8-sig") as output:
        writer=csv.writer(output)
        writer.writerow(["ID","Work Item Type","Title","Test Step","Step Action","Step Expected","Area Path","Assigned To","State"])
        for story,title,precondition,steps in CASES:
            for index,(action,expected) in enumerate([("Precondition and synthetic test data: "+precondition,"Isolated fixtures ready; no real user data")]+steps,1):
                writer.writerow(["","Test Case",f"AB#{story} - {title}",index,action,expected,"Anywhere_in_Israel",args.assignee,"Design"])
    print(f"Created {len(CASES)} Design cases; set an authorized assignee and review story links before import")
