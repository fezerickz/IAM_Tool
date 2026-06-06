"""
Generate the IT Access Manager Pro PDF user guide.
Run from the iam_pro/ directory:
    python3 packaging/generate_guide.py
Output: packaging/IAMPro_User_Guide.pdf
"""
from __future__ import annotations
from pathlib import Path
from fpdf import FPDF, XPos, YPos

OUT = Path(__file__).parent / "IAMPro_User_Guide.pdf"

ACCENT   = (92, 107, 192)
DARK     = (30,  30,  30)
MUTED    = (100, 100, 100)
LIGHT_BG = (245, 245, 243)
WHITE    = (255, 255, 255)
WARN_C   = (200, 100,   0)
OK_C     = ( 40, 130,  40)
ERR_C    = (180,  30,  30)


class Guide(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(18, 18, 18)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, "IT Access Manager Pro -- User Guide", align="L")
        self.cell(0, 6, f"Page {self.page_no()}", align="R",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.3)
        self.line(18, self.get_y(), 192, self.get_y())
        self.ln(3)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*MUTED)
        self.set_draw_color(*MUTED)
        self.set_line_width(0.2)
        self.line(18, self.get_y(), 192, self.get_y())
        self.ln(2)
        self.cell(0, 6, "IT Access Manager Pro v1.0", align="C")

    def cover(self):
        self.add_page()
        self.set_fill_color(*ACCENT)
        self.rect(0, 0, 210, 72, style="F")
        self.set_font("Helvetica", "B", 28)
        self.set_text_color(*WHITE)
        self.set_xy(18, 20)
        self.cell(0, 12, "IT Access Manager Pro", align="C",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font("Helvetica", "", 14)
        self.set_xy(18, 40)
        self.cell(0, 8, "User Guide  -  Version 1.0", align="C",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_fill_color(230, 233, 250)
        self.rect(0, 72, 210, 14, style="F")
        self.set_font("Helvetica", "I", 10)
        self.set_text_color(*MUTED)
        self.set_xy(18, 75)
        self.cell(0, 8,
                  "Single-user IT access request management - Windows & macOS",
                  align="C")
        self.ln(22)
        self.set_text_color(*DARK)

    def h1(self, text: str):
        self.ln(4)
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(*ACCENT)
        self.cell(0, 8, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.5)
        self.line(18, self.get_y(), 192, self.get_y())
        self.ln(3)
        self.set_text_color(*DARK)

    def h2(self, text: str):
        self.ln(3)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*DARK)
        self.cell(0, 6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def body(self, text: str, indent: int = 0):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*DARK)
        if indent:
            self.set_x(18 + indent)
        self.multi_cell(0, 5.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def bullet(self, text: str):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*DARK)
        self.set_x(22)
        self.cell(5, 5.5, "-")
        self.multi_cell(0, 5.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def kv(self, key: str, val: str):
        self.set_font("Helvetica", "B", 10)
        self.set_x(22)
        self.cell(36, 5.5, key, new_x=XPos.RIGHT, new_y=YPos.LAST)
        self.set_font("Helvetica", "", 10)
        self.multi_cell(0, 5.5, val, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def shortcut_row(self, keys: str, action: str):
        self.set_font("Courier", "B", 9)
        self.set_fill_color(*LIGHT_BG)
        self.set_text_color(*ACCENT)
        self.cell(42, 6, f"  {keys}", fill=True,
                  new_x=XPos.RIGHT, new_y=YPos.LAST)
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*DARK)
        self.cell(0, 6, f"  {action}",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def info_box(self, text: str, color=None):
        c = color or ACCENT
        y = self.get_y()
        self.set_font("Helvetica", "", 9.5)
        # measure height
        lines = self.multi_cell(165, 5, text, dry_run=True, output="LINES")
        h = len(lines) * 5 + 6
        self.set_fill_color(*c)
        self.rect(18, y, 3, h, style="F")
        self.set_fill_color(240, 242, 255)
        self.rect(21, y, 171, h, style="F")
        self.set_xy(25, y + 3)
        self.set_text_color(*DARK)
        self.multi_cell(163, 5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(3)


def build() -> None:
    pdf = Guide()
    pdf.cover()

    # ── 1. Overview ───────────────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("1.  Overview")
    pdf.body(
        "IT Access Manager Pro is a desktop application for managing IT access "
        "requests (REQ, RITM, INC tickets). All records are stored in a local "
        "SQLite database. Email integration works with your installed Outlook "
        "(Windows) or Apple Mail (macOS) client -- no cloud registration required."
    )
    pdf.h2("Three views")
    for item in [
        "Form Manager   -- create, edit, and track individual access requests",
        "Reports & Data -- search, filter, bulk-update, and export records",
        "IA Code Formatter -- generate FIGP/RRGP/FIBR/RRBR data group codes",
    ]:
        pdf.bullet(item)

    pdf.h2("Data storage")
    pdf.body(
        "All data is stored in a per-user directory:\n"
        "  Windows : %LOCALAPPDATA%\\IAMPro\\requests_db.sqlite\n"
        "  macOS   : ~/.local/share/IAMPro/requests_db.sqlite\n\n"
        "A daily backup (last 7 days) is created automatically on each startup."
    )

    # ── 2. Installation ───────────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("2.  Installation")
    pdf.h2("Windows")
    for step in [
        "Double-click IAMPro-1.0.0-Windows-Setup.exe.",
        "Follow the installer wizard -- no options to change.",
        "Launch from Start Menu: IT Access Manager Pro.",
        "The app creates its data directory on first launch.",
    ]:
        pdf.bullet(step)

    pdf.h2("macOS")
    for step in [
        "Open IAMPro-1.0.0-macOS.dmg.",
        "Drag 'IT Access Manager Pro.app' into the Applications shortcut.",
        "Eject the disk image.",
        "Launch from Applications or Spotlight.",
        "macOS may show a security prompt on first launch -- click Open.",
    ]:
        pdf.bullet(step)

    pdf.info_box(
        "Tip: if macOS blocks the app as 'unidentified developer', right-click "
        "the .app -> Open -> Open. This is a one-time step for unsigned apps."
    )

    # ── 3. Form Manager ───────────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("3.  Form Manager")
    pdf.body(
        "The Form Manager is where you create and edit access requests. "
        "Fields are grouped into four sections separated by dividers."
    )
    pdf.h2("Request section")
    pdf.kv("Request #",    "REQ, RITM, or INC number. Auto-uppercased as you type. "
                           "Leaving the field auto-loads a matching existing record.")
    pdf.kv("Request Type", "Add / Modify / Remove / New Hire / Departure.")
    pdf.kv("App Name",     "Inline autocomplete from your history.")

    pdf.h2("Employee section")
    pdf.body(
        "Full Name, Employee Email, Short ID, Employee #, Role, Requester Email.\n"
        "Leaving Full Name tries to auto-fill Short ID, Employee #, and Email "
        "from a previous request for the same person."
    )

    pdf.h2("IA Codes box -- smart features")
    for b in [
        "All text is auto-uppercased as you type.",
        "Duplicate 4-character codes are highlighted in orange.",
        "Double-click whitespace to select the whole space run.",
        "Smart reformatter: wrap content in  ,value1,value2,  or  space...space  "
        "then press Enter/Tab to join all valid codes with that separator.",
        "Ctrl+Z / Ctrl+Y for undo/redo.  Ctrl+Shift+U to uppercase a selection.",
    ]:
        pdf.bullet(b)

    pdf.h2("Work Notes box -- smart features")
    for b in [
        "Lines starting with # are highlighted (comment colour).",
        "Lines with a colon highlight the Label: prefix.",
        "Inline ghost-text autocomplete: Tab accepts, Enter accepts + new line.",
        "Click the [Pin] button beside the label to open the Snippets panel.",
        "Duplicate 4-character codes are highlighted in orange.",
    ]:
        pdf.bullet(b)

    # ── 4. Autosave ───────────────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("4.  Autosave")
    pdf.body(
        "Once a Request # is entered, any change to any field triggers a "
        "debounced autosave (800 ms after the last keystroke). The header shows "
        "'Saving...' then 'Saved'."
    )
    pdf.info_box(
        "REQ, RITM, and INC numbers trigger an immediate autosave on focus-out "
        "from the Request # field, even before other fields are filled."
    )
    pdf.body(
        "The Save Request button performs an explicit save and validates required "
        "fields (Request # and Full Name). Closing the app always saves settings."
    )

    # ── 5. Aging Alerts ───────────────────────────────────────────────────
    pdf.h1("5.  Request Aging Alerts")
    pdf.body(
        "When a non-closed request is loaded, a coloured badge appears in the "
        "Form Manager header showing the request age and SLA status."
    )
    pdf.kv("On track",  "More than 24 hours remain before the SLA due date.  (green)")
    pdf.kv("Due soon",  "Fewer than 24 hours remain before the SLA due date. (yellow)")
    pdf.kv("Overdue",   "The SLA due date has passed.                        (red)")
    pdf.ln(2)
    pdf.body("SLA windows by request type:")
    for t, h in [("New Hire", "48 h"), ("Add / Modify / Remove", "24 h"),
                 ("Departure", "4 h")]:
        pdf.bullet(f"{t}  ->  {h}")

    # ── 6. Duplicate Detection ────────────────────────────────────────────
    pdf.h1("6.  Duplicate Request Detection")
    pdf.body(
        "When you leave the Full Name or Employee # field, the app checks for "
        "other non-closed requests for that employee. If found, an amber banner "
        "appears below the template row:"
    )
    pdf.info_box(
        "[!]  2 other open requests found for John Smith",
        color=WARN_C,
    )
    pdf.body(
        "Click 'View ->' to open a list of those requests. "
        "Click any row to load it into the form."
    )

    # ── 7. Snippets ───────────────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("7.  Work Notes Snippets")
    pdf.body(
        "Snippets are reusable text blocks you can insert into Work Notes "
        "with a single click. Click the [Pin] button beside the Work Notes "
        "label to open the Snippets dialog."
    )
    pdf.h2("Using snippets")
    for b in [
        "Click a title on the left to preview its content on the right.",
        "Double-click a title (or click 'Insert into Notes') to insert at cursor.",
        "The dialog closes and the snippet text appears at the cursor position.",
    ]:
        pdf.bullet(b)

    pdf.h2("Managing snippets")
    for b in [
        "New   -- clear the form to create a new snippet.",
        "Save  -- save the current title and content (creates or updates).",
        "Delete -- remove the selected snippet after confirmation.",
    ]:
        pdf.bullet(b)

    pdf.body(
        "Five default snippets are provided on first launch. "
        "They are replaced by your own snippets on import."
    )

    # ── 8. Templates ──────────────────────────────────────────────────────
    pdf.h1("8.  Templates")
    pdf.h2("Form templates")
    pdf.body(
        "Select a template from the dropdown to pre-fill App Name, IA Codes, "
        "and Work Notes. Click 'Templates' to create, edit, or delete them."
    )
    pdf.h2("Email templates")
    pdf.body(
        "Click 'Emails' to manage email body templates. "
        "Supported placeholders: {full_name}, {req_num}, {app_name}, "
        "{short_id}, {emp_email}, {account_info}."
    )
    pdf.info_box(
        "Tip: add 'Account: <text>' on its own line in Work Notes -- "
        "the email composer extracts it as {account_info} automatically."
    )

    # ── 9. Email Compose ──────────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("9.  Email Compose")
    pdf.body(
        "Click 'Draft Email' (or press Ctrl+E) to open the compose dialog. "
        "Fields are pre-filled from the current form:"
    )
    pdf.kv("From",    "Editable -- enter a group mailbox address if needed. "
                      "The last-used address is remembered.")
    pdf.kv("To",      "Employee email.")
    pdf.kv("CC",      "Requester email.")
    pdf.kv("Subject", "Request # -- Application name.")
    pdf.kv("Body",    "Select a template; all {placeholders} are filled automatically.")
    pdf.body(
        "\nAll fields are fully editable before sending. Clicking Send opens "
        "a compose window in your local email client (Outlook on Windows, "
        "Apple Mail on macOS). No email is sent automatically."
    )

    # ── 10. Reports ───────────────────────────────────────────────────────
    pdf.h1("10.  Reports & Data")
    pdf.h2("KPI strip")
    for kpi in ["Closed Today", "This Week", "Avg Resolution time", "Overdue count"]:
        pdf.bullet(kpi)

    pdf.h2("Search and filter")
    pdf.body(
        "Use 'All Fields' mode (default) to search across every text field "
        "simultaneously. Type multiple space-separated words -- every word must "
        "appear somewhere in the record (AND logic).\n\n"
        "Switch the dropdown to a specific column (Req #, Date, Employee Name, "
        "App, Status) to filter by that column only."
    )
    pdf.h2("Overdue filter")
    pdf.body(
        "Click '[!] Overdue' to show only requests past their SLA due date. "
        "Click 'All' to return to the full list."
    )
    pdf.h2("Double-click a row")
    pdf.body(
        "Opens a floating detail popup with two tabs: Info (all fields) and "
        "History (structured audit timeline). Click 'Edit This Request' to "
        "load the record into Form Manager."
    )

    # ── 11. Bulk Status Update ────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("11.  Bulk Status Update")
    pdf.body(
        "Select multiple rows using Shift+click or Ctrl+click. When 2 or more "
        "rows are selected, a blue action bar appears at the bottom:"
    )
    pdf.info_box(
        "3 rows selected   Set status ->  [Open]  [In Progress]  [Pending]  [Closed]"
    )
    pdf.body(
        "Click any status button to update all selected records after confirmation. "
        "Right-clicking a multi-row selection shows the same options in a context menu."
    )

    # ── 12. IA Code Formatter ─────────────────────────────────────────────
    pdf.h1("12.  IA Code Formatter")
    pdf.body(
        "Generates Data Group codes from a name and a list of IA codes. "
        "Specific to systems using FIGP/RRGP/FIBR/RRBR prefixes."
    )
    pdf.h2("Formula (FIGP / RRGP templates)")
    pdf.body(
        "PREFIX  +  Lastname[0]  +  Firstname[0]  +  IAcode[:2]\n"
        "Example:  Smith / John / AB13  ->  FIGPSJAB",
        indent=6,
    )
    pdf.h2("Steps")
    for b in [
        "Enter First Name and Last Name -- username preview updates live.",
        "Paste IA codes (comma or newline separated).",
        "Choose a template (FIGP & RRGP, FIBR & RRBR, etc.).",
        "The Formula Preview label shows the first result before generating.",
        "Click [Generate] -- results appear one per line.",
        "Click [Apply to Form] to paste the results into IA Codes in Form Manager.",
    ]:
        pdf.bullet(b)

    # ── 13. Database Import ───────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("13.  Importing an Existing Database")
    pdf.body(
        "Press Ctrl+I to open the Import wizard. Select your old "
        "requests_db.sqlite file and click Import."
    )
    pdf.h2("Merge rules")
    for b in [
        "Requests are matched by Request # -- existing records are not overwritten.",
        "New records from the old database are inserted.",
        "Templates and email templates from the old database replace the defaults.",
        "The old audit_log text column is migrated to the new structured format.",
    ]:
        pdf.bullet(b)
    pdf.info_box(
        "The import runs in a background thread -- the app stays responsive. "
        "A summary shows: Imported / Skipped / Errors."
    )

    # ── 14. Keyboard Shortcuts ────────────────────────────────────────────
    pdf.h1("14.  Keyboard Shortcuts")
    for keys, action in [
        ("Ctrl + N",        "New request -- clears the form"),
        ("Ctrl + S",        "Force-save the current form"),
        ("Ctrl + E",        "Open email compose dialog"),
        ("Ctrl + F",        "Jump to Reports search field"),
        ("Ctrl + I",        "Open database import wizard"),
        ("Ctrl + Z",        "Undo in IA Codes / Work Notes"),
        ("Ctrl + Y",        "Redo in IA Codes / Work Notes"),
        ("Ctrl+Shift+U",    "Uppercase the selected text"),
        ("Tab",             "Accept inline autocomplete suggestion"),
        ("Enter",           "Accept suggestion + move to next line (Work Notes)"),
        ("Escape",          "Dismiss autocomplete suggestion"),
    ]:
        pdf.shortcut_row(keys, action)

    # ── 15. Backup and Logs ───────────────────────────────────────────────
    pdf.add_page()
    pdf.h1("15.  Backup and Logs")
    pdf.h2("Automatic daily backup")
    pdf.body(
        "Each startup creates one backup per day in the data directory, named "
        "requests_YYYYMMDD.bak.sqlite. The 7 most recent daily backups are "
        "kept; older ones are deleted automatically."
    )
    pdf.h2("Manual backup")
    pdf.body(
        "In the Reports tab click '[Save] Backup'. Choose a folder -- the "
        "database is copied there with a timestamp in the filename."
    )
    pdf.h2("Log file")
    pdf.body(
        "Click the [Log] button in the Form Manager header to open the "
        "rotating log file (iam.log, max 5 MB x 3 backups) in your default "
        "text editor. Useful for diagnosing startup or email errors."
    )
    pdf.h2("Data directory locations")
    pdf.body(
        "Windows : %LOCALAPPDATA%\\IAMPro\\\n"
        "macOS   : ~/.local/share/IAMPro/"
    )

    pdf.output(str(OUT))
    size_kb = OUT.stat().st_size // 1024
    print(f"Guide written: {OUT}  ({size_kb} KB,  {pdf.page_no()} pages)")


if __name__ == "__main__":
    build()
